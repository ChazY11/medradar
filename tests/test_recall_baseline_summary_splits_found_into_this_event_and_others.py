"""`关键词覆盖 8/10` and `同事件发现 1/10` leave the other seven to be worked out by subtraction.

R20's conclusion (`docs/radar/RECALL_BASELINE_V0_RESULT.md`) is that the seven are **another, later event** on
the same company and product - not this one. A reader who only sees the two headline numbers can recover the
count (8 − 1 = 7) but not *which kind* of non-discovery those seven are, and the two kinds mean different
things:

* **另一件事** - the row carries a world date, it is outside ±`SAME_EVENT_DAYS`, so the corpus has a different
  event for the same company and product. Real coverage, not this event.
* **世界日期未核** - the row has no usable date at all. Nothing can be said about whether it is this event, so it
  is not a counter-example and not a miss.

Both are counted separately in the report (`other_event`, `world_date_unverified`) and printed, so the split is
read rather than inferred. No number from R20 changes: `found`, `same_event`, `discovery_rate` and
`keyword_coverage` are the same values this file asserts as well.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from tools.ops.recall_baseline import main, run

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""

# Four shapes at once: this event, another event, a row with no usable date, and nothing at all.
_EVENTS = [
    {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
     "company_any": ["Masimo"], "product_any": ["Rad-97"], "what": "this event"},
    {"id": "philips-trilogy-2021", "date": "2021-06-01", "kind": "safety_event",
     "company_any": ["Philips"], "product_any": ["Trilogy"], "what": "another event, 1,700 days later"},
    {"id": "getinge-hamilton-2024", "date": "2024-03-01", "kind": "safety_event",
     "company_any": ["Getinge"], "product_any": ["Hamilton"], "what": "a hit with no date in the row"},
    {"id": "edwards-pascal-2022", "date": "2022-01-01", "kind": "safety_event",
     "company_any": ["Edwards"], "product_any": ["PASCAL"], "what": "not in the corpus at all"},
]


def _ledger(tmp_path: Path) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", [
        ("obs-same", "openfda_recall", "Masimo Rad-97 pulse oximeter recall",
         "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None),
        ("obs-other", "openfda_recall", "Philips Trilogy Evo ventilator recall",
         "2026-03-02T00:00:00Z", "2026-03-02T00:00:00Z", None),
        ("obs-undated", "openfda_recall", "Getinge Hamilton ventilator recall",
         "2026-01-01T00:00:00Z", None, None),
    ])
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                "events": _EVENTS}, ensure_ascii=False), encoding="utf-8")
    return path


def test_the_found_count_is_split_into_this_event_another_event_and_unrated(tmp_path: Path):
    report = run(str(_ledger(tmp_path)), str(_baseline(tmp_path)))

    assert report["events"] == 4
    assert report["found"] == 3
    assert report["missed"] == 1
    assert report["same_event"] == 1, "only Masimo Rad-97 falls inside ±90 days"
    assert report["other_event"] == 1, "Philips Trilogy is dated, and 1,700 days is another event"
    assert report["world_date_unverified"] == 1, "the Getinge row carries no date at all"
    assert (report["same_event"] + report["other_event"] + report["world_date_unverified"]
            == report["found"]), "the three kinds partition `found`; nothing is counted twice or dropped"


def test_the_rates_are_unchanged_by_this_split(tmp_path: Path):
    """The split adds a reading of `found`; it must not move the two numbers R20 quoted."""
    report = run(str(_ledger(tmp_path)), str(_baseline(tmp_path)))

    assert report["discovery_rate"] == 0.25
    assert report["keyword_coverage"] == 0.75
    assert report["match_scope"] == "corpus-wide"


def test_the_report_prints_the_split_instead_of_leaving_it_to_subtraction(tmp_path: Path, capsys):
    db, baseline = _ledger(tmp_path), _baseline(tmp_path)

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "其中：另一件事 1 条" in out
    assert "世界日期未核 1 条" in out
    assert out.index("关键词覆盖") < out.index("其中：另一件事"), "the split explains the coverage line above it"
    assert "不是没发现" in out, "an unrated row is not a miss, and the line has to say so"


def test_an_undated_row_is_not_reported_as_another_event(tmp_path: Path):
    """The two non-discovery kinds are different claims; an unrated row must not be sold as a counter-example."""
    report = run(str(_ledger(tmp_path)), str(_baseline(tmp_path)))
    getinge = next(item for item in report["results"] if item["id"] == "getinge-hamilton-2024")

    assert getinge["found"] is True
    assert getinge["world_date"] is None
    assert getinge["same_event"] is False


def test_a_run_with_no_other_event_prints_no_split_line(tmp_path: Path, capsys):
    """Only the kinds that occur are named. A zero count still puts the words on screen - and two existing tests
    read a one-row ledger and assert 「另一件事」/「世界日期未核」 are absent for a row the tool does rate."""
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", [
        ("obs-same", "openfda_recall", "Masimo Rad-97 pulse oximeter recall",
         "2024-02-20T00:00:00Z", "2024-02-15T00:00:00Z", None)])
    connection.commit()
    connection.close()
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                    "match_rule": {"scope": "corpus-wide", "same_event_days": 90},
                                    "events": [_EVENTS[0]]}, ensure_ascii=False), encoding="utf-8")

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "其中：" not in out, "nothing to split: the single hit is this event"
    assert "另一件事" not in out and "世界日期未核" not in out
