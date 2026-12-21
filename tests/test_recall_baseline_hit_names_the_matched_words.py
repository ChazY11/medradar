"""A hit line must say **which** of the sample row's words made it a hit, and out of how many.

Measured on the shipped sample (`docs/radar/RECALL_BASELINE_V0_VERIFICATION.json`, 2026-12-20):
`masimo-rad97-2024` declares three product words (`Rad-97`, `Radical`, `pulse oximeter`), the primary-source
witness is a **Rad-G**, and the only one of the three in that record's description is the family word
`pulse oximeter`. The report counted it in the discovery-rate numerator as 「同一件事」 and the one fact §五 had
to state by hand was that the model name never matched.

Three behaviours are load-bearing:

1. Each hit candidate carries `company_words_matched` / `product_words_matched`, and the result row carries
   `company_words_offered` / `product_words_offered`, so `1/3` is visible instead of an unreadable single word.
2. The CLI prints `命中词 公司 …（k/n） · 产品 …（k/n）` on the `✓` line **and** on the witness `↑` line, each
   naming the words of the row it prints.
3. No judgement is added: which words are "generic" stays the reader's call; the tool only shows what matched.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import _matched_words_text, _words_hit, main, run

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

# The Masimo shape: one family word matched out of three product words offered.
_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97", "Radical", "pulse oximeter"],
           "what": "Masimo Rad-97 召回"}

# The HawkOne shape: the sample date is drifted away from the witness date, so the witness hit is printed
# under a different headline row and must carry its own matched words.
_HAWKONE = {"id": "medtronic-hawkone-2024", "date": "2024-09-01", "kind": "safety_event",
            "company_any": ["Medtronic"], "product_any": ["HawkOne", "Directional Atherectomy", "catheter"],
            "what": "Medtronic HawkOne 斑块旋切系统召回"}


def _ledger(tmp_path: Path, observations: list[tuple] = (), events: list[tuple] = ()) -> Path:
    db = tmp_path / "radar.db"
    if db.exists():
        return db
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", events)
    connection.commit()
    connection.close()
    return db


def _sample(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "sample.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


def _sidecar(sample: Path, event_id: str, witness_date: str) -> Path:
    import hashlib

    path = sample.with_name(sample.stem + "_VERIFICATION.json")
    path.write_text(json.dumps({"schema": "medradar.recall_baseline_verification.v0",
                                "checked_at": "2026-12-21T00:00:00Z",
                                "sample": {"sha256": hashlib.sha256(sample.read_bytes()).hexdigest()},
                                "events": [{"id": event_id, "verdict": "drifted", "drift_days": -956,
                                            "sample_date": "2024-09-01",
                                            "witness": {"date": witness_date, "record_id": "R-1",
                                                        "text": "a device"}}]},
                               ensure_ascii=False), encoding="utf-8")
    return path


def test_words_hit_is_case_insensitive_and_returns_the_rows_own_words():
    assert _words_hit("MASIMO rad-97 recall", ["Masimo", "Medtronic"]) == ["Masimo"]
    assert _words_hit("Masimo Rad-97 recall", ["Rad-97", "Radical", "pulse oximeter"]) == ["Rad-97"]
    assert _words_hit("Masimo Rad-G pulse oximeter recall",
                      ["Rad-97", "Radical", "pulse oximeter"]) == ["pulse oximeter"]
    assert _words_hit(None, ["Masimo"]) == []


def test_a_hit_on_one_family_word_out_of_three_prints_the_fraction(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-G Pulse Oximeter recall",
                             "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None)])
    sample = _sample(tmp_path, [_MASIMO])

    report = run(str(db), str(sample))
    row = report["results"][0]
    best = row["best"]

    assert best["company_words_matched"] == ["Masimo"]
    assert best["product_words_matched"] == ["pulse oximeter"]
    assert row["company_words_offered"] == 1
    assert row["product_words_offered"] == 3
    assert _matched_words_text(row, best) == "命中词 公司 Masimo（1/1） · 产品 pulse oximeter（1/3）"


def test_the_cli_prints_the_matched_words_on_the_hit_line(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-G Pulse Oximeter recall",
                             "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None)])
    sample = _sample(tmp_path, [_MASIMO])

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    hit = next(line for line in out.splitlines() if line.strip().startswith("✓ "))
    assert "命中词 公司 Masimo（1/1） · 产品 pulse oximeter（1/3）" in hit
    assert hit.index("命中词") < hit.index("Masimo Rad-G"), "the words come before the title they matched"


def test_an_intel_event_hit_also_carries_its_matched_words(tmp_path: Path):
    db = _ledger(tmp_path, events=[("ev-1", "pma_supplement", "Masimo Rad-97 PMA supplement",
                                    "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z")])
    sample = _sample(tmp_path, [_MASIMO])

    report = run(str(db), str(sample))
    best = report["results"][0]["best"]

    assert best["kind"] == "event"
    assert best["company_words_matched"] == ["Masimo"]
    assert best["product_words_matched"] == ["Rad-97"]


def test_the_witness_arrow_line_names_its_own_rows_matched_words(tmp_path: Path, capsys):
    """The `↑` line prints a different row from the headline; it must carry that row's matched words."""
    witness_hit = ("w-2022", "openfda_recall", "Medtronic HawkOne Directional Atherectomy catheter recall",
                   "2022-01-22T00:00:00Z", "2022-01-20T00:00:00Z", "2022-01-20T00:00:00Z")
    other_event = ("w-2025", "openfda_recall", "Medtronic HawkOne recall",
                   "2025-06-04T00:00:00Z", "2025-06-03T00:00:00Z", "2025-06-03T00:00:00Z")
    db = _ledger(tmp_path, [witness_hit, other_event])
    sample = _sample(tmp_path, [_HAWKONE])
    _sidecar(sample, "medtronic-hawkone-2024", "2022-01-19")

    report = run(str(db), str(sample))
    row = report["results"][0]
    witness_best = row["witness_best"]
    assert witness_best["id"] == "w-2022"
    assert witness_best["product_words_matched"] == ["HawkOne", "Directional Atherectomy", "catheter"]

    assert main(["--db", str(db), "--baseline", str(sample)]) == 0
    out = capsys.readouterr().out
    arrow = next(line for line in out.splitlines() if line.strip().startswith("↑ 一手见证日期"))
    assert "命中词 公司 Medtronic（1/1） · 产品 HawkOne / Directional Atherectomy / catheter（3/3）" in arrow


def test_matched_words_text_without_an_offered_count_prints_the_bare_words():
    """A row that carries no offered count (e.g. hand-written JSON) prints the words without a fraction."""
    row = {"company_words_matched": ["Masimo"], "product_words_matched": ["Rad-97"]}
    assert _matched_words_text(row) == "命中词 公司 Masimo · 产品 Rad-97"


def test_a_miss_still_carries_the_offered_counts(tmp_path: Path):
    """No hit means no matched words, but the denominator stays on the JSON so a miss is still comparable."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Philips Trilogy recall",
                             "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None)])
    sample = _sample(tmp_path, [_MASIMO])

    report = run(str(db), str(sample))
    row = report["results"][0]

    assert row["found"] is False
    assert row["company_words_offered"] == 1
    assert row["product_words_offered"] == 3
    assert "best" not in row
