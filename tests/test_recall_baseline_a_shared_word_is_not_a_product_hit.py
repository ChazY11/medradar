"""A word listed as both a company word and a product word made the hit by itself.

`docs/radar/RECALL_BASELINE_V0_RESULT.md` records R20's hit on `medtronic-minimed780g-2023`: the row matched
`openfda_recall` on a 「MiniMed 620G 召回」 title (判読: 另一件事 — the 780G approval, not a 620G recall). The
word that made it a hit was `MiniMed`, which the sample lists under `company_any` **and** under `product_any`.
So 「同公司 ∩ 同产品」 was satisfied by the company name itself, and the product word `780G` never appeared.

The rule is now: a product word that is also a company word (case-insensitive) counts for the **company** side
only. Two things follow and both are pinned here:

* a title carrying only the shared word is **not** a keyword hit — it is counted as the company side alone, and
  the miss says so (`product_words_absent`) instead of 「未发现」 being read as a coverage gap;
* the narrowing is a printed fact, not a silent change to the number: `run()` reports the rows and the words
  (`shared_word_rows` / `shared_product_words`), and a row left with no product word leaves both denominators
  with the problem `only_company_words`, like an empty `product_any`.

The hit line also names the two words that earned it: without them a reader cannot tell a product match from a
category match (`edwards-pascal-2022` hit on `mitral`, which is in every mitral-valve title).
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import _matched_words, _shared_words, _word_lists, main, run, search

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

# The shipped row, copied verbatim: `MiniMed` is in **both** lists.
_MINIMED = {"id": "medtronic-minimed780g-2023", "date": "2023-04-21", "kind": "regulatory_approval",
            "company_any": ["Medtronic", "MiniMed"], "product_any": ["780G", "MiniMed"],
            "what": "Medtronic MiniMed 780G 胰岛素闭环系统获得 FDA 批准"}


def _ledger(tmp_path: Path, observations: list[tuple]) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def test_the_shipped_row_lists_one_word_on_both_sides():
    """If the sample is ever edited to drop MiniMed, this fix has nothing left to guard - say so here."""
    assert _shared_words(_MINIMED) == ["MiniMed"]
    company, product, problem = _word_lists(_MINIMED)
    assert problem is None
    assert company == ["Medtronic", "MiniMed"], "the shared word stays on the company side"
    assert product == ["780G"], "and it no longer counts as a product word"


def test_the_shared_word_case_folds():
    event = {"company_any": ["MiniMed"], "product_any": ["minimed", "780G"]}
    assert _shared_words(event) == ["minimed"]
    assert _word_lists(event)[:2] == (["MiniMed"], ["780G"])


def test_a_title_carrying_only_the_shared_word_is_not_a_hit(tmp_path: Path, capsys):
    """「MiniMed 620G 召回」: the company word is there, the product word (780G) is not - so, no hit."""
    db = _ledger(tmp_path, [("obs-620g", "openfda_recall", "Medtronic MiniMed 620G insulin pump recall",
                             "2025-01-31T00:00:00Z", "2025-01-30T00:00:00Z", "2025-01-31T00:00:00Z")])
    baseline = _baseline(tmp_path, [_MINIMED])
    report = run(str(db), str(baseline))
    item = report["results"][0]

    assert item["found"] is False, "the shared word must not make the hit on its own"
    assert item["miss_reason"] == "product_words_absent", "the company word matched, the product word did not"
    assert item["company_only_rows"] == 1
    assert report["found"] == 0
    assert report["keyword_coverage"] == 0.0
    assert report["shared_word_rows"] == 1
    assert report["shared_product_words"] == {"medtronic-minimed780g-2023": ["MiniMed"]}

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "产品词与公司词重叠 1 条（medtronic-minimed780g-2023: MiniMed）" in out
    assert "只算公司命中" in out


def test_a_title_with_the_real_product_word_is_still_a_hit_and_names_its_words(tmp_path: Path, capsys):
    """「MiniMed 780G」 carries both sides - company `Medtronic`/`MiniMed` and product `780G` - and prints them."""
    db = _ledger(tmp_path, [("obs-780g", "openfda_recall", "Medtronic MiniMed 780G system correction",
                             "2023-05-02T00:00:00Z", "2023-04-25T00:00:00Z", "2023-04-25T00:00:00Z")])
    baseline = _baseline(tmp_path, [_MINIMED])
    report = run(str(db), str(baseline))
    item = report["results"][0]

    assert item["found"] is True
    assert item["matched_company"] == "Medtronic"
    assert item["matched_product"] == "780G", "the product word that earned the hit, not the shared one"
    assert item["same_event"] is True
    assert item["latency_days"] == 7.0

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "词 Medtronic ∩ 780G" in out


def test_a_row_left_with_only_company_words_is_unsearchable_not_a_miss(tmp_path: Path, capsys):
    """`product_any: ["MiniMed"]` narrowed to nothing: neither found nor missed, out of both denominators."""
    event = {"id": "only-shared", "date": "2023-04-21", "kind": "regulatory_approval",
             "company_any": ["Medtronic", "MiniMed"], "product_any": ["MiniMed"], "what": "只有共享词的一行"}
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Medtronic MiniMed 780G system correction",
                             "2023-05-02T00:00:00Z", "2023-04-25T00:00:00Z", "2023-04-25T00:00:00Z")])
    baseline = _baseline(tmp_path, [event])
    report = run(str(db), str(baseline))
    item = report["results"][0]

    assert item["sample_words_invalid"] is True
    assert item["sample_words_problem"] == {"field": "product_any", "problem": "only_company_words"}
    assert report["events_searchable"] == 0 and report["events_rated"] == 0
    assert report["keyword_coverage"] is None and report["discovery_rate"] is None
    assert report["shared_word_rows"] == 1

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "only_company_words" in out
    assert "不计入任何分母" in out


def test_the_matched_words_are_reported_on_the_candidate_itself(tmp_path: Path):
    """`search()` carries the two words, so the JSON report - not only the printed line - says why it hit."""
    db = _ledger(tmp_path, [("obs-780g", "openfda_recall", "Medtronic MiniMed 780G system correction",
                             "2023-05-02T00:00:00Z", "2023-04-25T00:00:00Z", "2023-04-25T00:00:00Z")])
    connection = sqlite3.connect(db)
    connection.row_factory = sqlite3.Row
    try:
        item = search(connection, _MINIMED)
    finally:
        connection.close()

    assert item["matched_company"] == "Medtronic"
    assert item["matched_product"] == "780G"


def test_matched_words_picks_the_first_word_in_declared_order():
    company, product = _matched_words("Medtronic MiniMed 780G", ["Medtronic", "MiniMed"], ["780G"])
    assert (company, product) == ("Medtronic", "780G")
    assert _matched_words("nothing here", ["Medtronic"], ["780G"]) == (None, None)


def test_the_declared_rule_file_says_a_shared_word_counts_once():
    """The file declares the rule the tool implements - the drift this pair of files was caught on before."""
    baseline = Path(__file__).resolve().parent.parent / "docs" / "radar" / "RECALL_BASELINE_V0.json"
    how = json.loads(baseline.read_text(encoding="utf-8"))["match_rule"]["how"]
    assert "同一个词不能同时算两边" in how
    assert "shared_word_rows" in how and "shared_product_words" in how
