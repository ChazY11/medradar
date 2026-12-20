"""The sample row's word lists are the **search input**: an unusable one is a broken row, not a finding.

`RECALL_BASELINE_V0.json` ships ten rows whose `company_any` / `product_any` are lists of words, and
`tools/ops/recall_baseline.py` passes them straight to `_sides()`:

    any(word.lower() in lowered for word in product_any)

Measured on a synthetic ledger 2026-12-21 (the corpus holds a Masimo Rad-97 recall and a Medtronic HawkOne
recall; one sample row is malformed), every non-list shape produced a number that looked like a finding about
the corpus:

* `"product_any": "Axonics"` — a bare string is iterated **character by character**, so the word `a` matches
  the unrelated Masimo title: `found 1`, `keyword_coverage 1.0`;
* `"product_any": ["", "Axonics"]` — the empty string is in **every** title: matched the Medtronic HawkOne
  recall;
* `"product_any": [780]` — `AttributeError: 'int' object has no attribute 'lower'`, and the run ended;
* `"product_any": []` — reported as `miss_reason: product_words_absent`, i.e. the reader was told the corpus
  spells the product differently when the row had never named a product;
* a missing `product_any` key — `KeyError`, and **all** rows produced nothing.

All five are one condition: the row cannot be **searched**, which is neither found nor missed. The fix keeps
the row and keeps the denominators honest:

* it leaves **both** denominators — `events_rated` (discovery rate) and `events_searchable` (keyword coverage) —
  because the corpus question was never asked;
* it is **not** counted in `missed`: 「未发现」 is a coverage claim, and this row makes none;
* the field and the problem are named (`sample_words_problem`) and the id is printed, so the row can be fixed;
* a run whose rows are all unsearchable reports `None`, not `0.0%`, and every other row is still processed.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from tools.ops.recall_baseline import main, run

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

# Disclosed 2024-02-20, first observed 2024-02-25 — a 5.0-day disclosure → discovery, inside ±90 of 2024-05-01.
_RAD97 = ("obs-1", "openfda_recall", "Masimo Rad-97 recall", "2024-02-25T00:00:00Z",
          "2024-02-15", "2024-02-20T00:00:00Z")
# A second, unrelated recall, so a character-iterated word list has something wrong to match.
_HAWKONE = ("obs-2", "openfda_recall", "Medtronic HawkOne atherectomy recall",
            "2024-09-05T00:00:00Z", "2024-09-01", "2024-09-02T00:00:00Z")

_GOOD = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
         "company_any": ["Masimo"], "product_any": ["Rad-97"], "what": "Masimo 血氧设备召回"}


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


def _bad(event_id: str, **overrides) -> dict:
    row = {"id": event_id, "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Medtronic"], "product_any": ["HawkOne"], "what": "行本身有问题"}
    row.update(overrides)
    return row


_BROKEN = {
    "missing_key": _bad("row-missing-key", product_any=None),
    "bare_string": _bad("row-bare-string", product_any="Axonics"),
    "empty_list": _bad("row-empty-list", product_any=[]),
    "int_word": _bad("row-int-word", product_any=[780]),
    "blank_word": _bad("row-blank-word", product_any=["  "]),
    "empty_string_word": _bad("row-empty-string", product_any=["", "HawkOne"]),
}


def _without(key: str) -> dict:
    """`None` in `_BROKEN` means "the key is absent from the row", not "the value is null"."""
    row = dict(_BROKEN[key])
    if row.get("product_any") is None:
        row.pop("product_any")
    return row


@pytest.mark.parametrize("name,problem", [
    ("missing_key", "missing"),
    ("bare_string", "not_a_list"),
    ("empty_list", "empty"),
    ("int_word", "word_not_a_string"),
    ("blank_word", "blank_word"),
    ("empty_string_word", "blank_word"),
])
def test_an_unusable_word_list_is_a_broken_row_not_a_finding(tmp_path: Path, name: str, problem: str):
    """No crash, no character-by-character match, and the field and problem are named."""
    ledger = _ledger(tmp_path, [_RAD97, _HAWKONE])
    row = _without(name)
    report = run(str(ledger), str(_baseline(tmp_path, [_GOOD, row])))
    item = next(result for result in report["results"] if result["id"] == row["id"])

    assert item["sample_words_invalid"] is True
    assert item["sample_words_problem"] == {"field": "product_any", "problem": problem}
    assert item["found"] is False, "an unsearchable row is not a hit, whichever title is in the corpus"
    assert report["sample_words_invalid"] == 1
    assert report["sample_words_invalid_ids"] == [row["id"]]
    assert report["events_searchable"] == 1, "it leaves the keyword-coverage denominator"
    assert report["events_rated"] == 1, "and the discovery-rate denominator"
    assert report["missed"] == 0, "「未发现」 is a coverage claim; this row makes none"
    assert report["found"] == 1, "the good row is still searched and still found"
    assert report["keyword_coverage"] == 1.0, "1 found / 1 searchable — the broken row is not in the denominator"
    assert report["discovery_rate"] == 1.0
    assert report["other_event"] == 0 and report["world_date_unverified"] == 0


def test_a_bare_string_is_not_iterated_character_by_character(tmp_path: Path):
    """Before the fix `"Axonics"` contributed the word `a`, which matched the unrelated Masimo title."""
    ledger = _ledger(tmp_path, [_RAD97])
    report = run(str(ledger), str(_baseline(tmp_path, [_bad("row-bare-string", product_any="Axonics")])))
    item = report["results"][0]

    assert item["found"] is False, "`a` in 「Masimo Rad-97 recall」 must not count as the product `Axonics`"
    assert report["found"] == 0
    assert report["keyword_coverage"] is None, "no searchable row means no coverage rate, not 0.0%"
    assert report["discovery_rate"] is None, "and no discovery rate either"


def test_an_empty_list_is_not_reported_as_a_corpus_word_form_problem(tmp_path: Path):
    """`[]` used to print `miss_reason: product_words_absent` — a statement about the corpus it never asked."""
    ledger = _ledger(tmp_path, [_RAD97, _HAWKONE])
    report = run(str(ledger), str(_baseline(tmp_path, [_bad("row-empty-list", product_any=[])])))
    item = report["results"][0]

    assert item.get("miss_reason") is None, "no miss reason at all: the row was never searched"
    assert item["sample_words_problem"]["problem"] == "empty"


def test_a_missing_key_does_not_end_the_other_rows(tmp_path: Path):
    """Before: `KeyError` and all ten rows produced nothing."""
    ledger = _ledger(tmp_path, [_RAD97])
    events = [_without("missing_key"), _GOOD]
    report = run(str(ledger), str(_baseline(tmp_path, events)))

    assert report["events"] == 2, "both rows are still reported"
    assert report["found"] == 1, "the well-formed row after the broken one is still searched"
    assert report["discovery_rate"] == 1.0


def test_the_other_rows_latency_is_untouched(tmp_path: Path):
    """The fix is about the broken row only: a good row beside it keeps its latency and its rate."""
    ledger = _ledger(tmp_path, [_RAD97])
    report = run(str(ledger), str(_baseline(tmp_path, [_GOOD, _without("bare_string")])))
    good = next(item for item in report["results"] if item["id"] == "masimo-rad97-2024")

    assert good["same_event"] is True
    assert good["latency_days"] == 5.0
    assert report["latency_median_days"] == 5.0
    assert report["latency_n"] == 1


def test_the_report_names_the_row_and_says_it_is_in_no_denominator(tmp_path: Path, capsys):
    ledger = _ledger(tmp_path, [_RAD97, _HAWKONE])
    baseline = _baseline(tmp_path, [_GOOD, _bad("row-bare-string", product_any="Axonics")])

    assert main(["--db", str(ledger), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "同事件发现 1/1 (100.0%)" in out, "the rate is over the rated rows"
    assert "分母 1 = 2 条中剔除 1 条词表不可用" in out, "the denominator says which rows left it and why"
    assert "关键词覆盖 1/1 (100.0%)" in out, "the broken row leaves the coverage denominator too"
    assert "样本词表不可用 1 条（row-bare-string）" in out, "the id is named, not just a count"
    assert "无法检索 · product_any 为 not_a_list" in out, "the field and the problem are printed"
    assert "未发现 0" in out, "the unsearchable row is not counted as a miss"
    assert "✗ row-bare-string            未发现" not in out, "and no row is printed as 「未发现」 for it"


def test_a_row_that_is_broken_both_ways_does_not_claim_it_stays_in_keyword_coverage(tmp_path: Path, capsys):
    """A broken date alone stays in keyword coverage; a broken word list leaves it. Both together: neither."""
    ledger = _ledger(tmp_path, [_RAD97])
    both = _bad("row-both", date="15/02/2024", product_any="HawkOne")
    baseline = _baseline(tmp_path, [both])

    report = run(str(ledger), str(baseline))
    assert report["sample_date_invalid"] == 1 and report["sample_words_invalid"] == 1
    assert report["events_rated"] == 0 and report["events_searchable"] == 0, "one row, excluded from both"
    assert report["discovery_rate"] is None and report["keyword_coverage"] is None

    assert main(["--db", str(ledger), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out
    assert "剔除 1 条（1 条样本日期不可用、1 条词表不可用，其中 1 条两者皆是）" in out, (
        "the two counts overlap on the same row; the excluded count is stated once, not summed")
    assert "仍计入关键词覆盖\n" not in out, "this row is not in keyword coverage either"
    assert "另有 1 条词表也不可检索，两项都不计" in out


def test_the_shipped_sample_has_no_unsearchable_row(tmp_path: Path):
    """Pinned against the real file: all ten rows name two non-empty word lists."""
    import tools.ops.recall_baseline as recall_baseline

    sample = Path(__file__).resolve().parents[1] / "docs" / "radar" / "RECALL_BASELINE_V0.json"
    baseline = json.loads(sample.read_text(encoding="utf-8"))
    report = run(str(_ledger(tmp_path, [_RAD97])), str(sample))

    assert report["events"] == len(baseline["events"]) == 10
    assert report["sample_words_invalid"] == 0
    assert report["events_searchable"] == report["events"] == report["events_rated"]
    assert recall_baseline._word_lists(baseline["events"][0])[2] is None


def test_the_declaration_in_the_sample_file_names_this_rule():
    """The `match_rule` prose is a claim to the reader; it has to name what the tool now does."""
    rule = json.loads((Path(__file__).resolve().parents[1] / "docs" / "radar"
                       / "RECALL_BASELINE_V0.json").read_text(encoding="utf-8"))["match_rule"]
    declared = rule["sample_words"]

    assert "events_searchable" in declared and "events_rated" in declared, (
        "the declaration has to say the row leaves **both** denominators")
    for problem in ("missing", "not_a_list", "empty", "word_not_a_string", "blank_word"):
        assert problem in declared, f"the declared rule never names the {problem} shape the tool detects"
    assert "不计入任何分母" in declared
