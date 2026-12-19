"""Two ways the latency column still stated something that was not a disclosure→discovery measurement.

Measured on a synthetic ledger on this box (TZ=Asia/Shanghai, 2026-12-19) - the production ledger is not here,
so the shape is what the tool printed, not a production number:

1. **A naive date was parsed in the machine's local zone.** `published_at = "2024-02-20"` (a regulator's posted
   date has no time) became 2024-02-19T16:00Z, so the report printed `世界日期 2024-02-19` - a date the row does
   not carry - and a row first observed 2024-02-21T00:00Z printed **1.3 天** where disclosure to discovery is
   **1.0**. The offset of whichever machine ran the tool sat inside the number and inside the ±90-day
   `same_event` decision.

2. **An observation that precedes its own public date produced a negative latency.** A row dated `published_at`
   2024-03-10 and `first_observed_at` 2024-02-25 printed 「同事件时延中位数 **-14.0 天**」, and that negative
   entered the median as if it were the fastest discovery in the sample. We cannot have seen something before it
   was public: the two dates contradict, so there is no number and the line names the two dates.

Both are pinned here. The 8/10 keyword coverage and 1/10 same-event figures of EVOLUTION-002 R20 do not read the
latency column and are unchanged.
"""
from __future__ import annotations

import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path

from tools.ops.recall_baseline import _moment, main, run

_SCHEMA = """
CREATE TABLE observation (observation_id TEXT, source TEXT, title TEXT,
                          first_observed_at TEXT, event_at TEXT, published_at TEXT);
CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
                          first_detected_at TEXT, event_date TEXT);
"""


def _ledger(tmp_path: Path, observations: list[tuple], events: list[tuple] | None = None) -> Path:
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.executescript(_SCHEMA)
    connection.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?)", observations)
    connection.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", events or [])
    connection.commit()
    connection.close()
    return db


def _baseline(tmp_path: Path, events: list[dict]) -> Path:
    path = tmp_path / "baseline.json"
    path.write_text(json.dumps({"schema": "medradar.recall_baseline.v0",
                                "match_rule": {"window_before_days": 90, "window_after_days": 540},
                                "events": events}, ensure_ascii=False), encoding="utf-8")
    return path


_MASIMO = {"id": "masimo-rad97-2024", "date": "2024-05-01", "kind": "safety_event",
           "company_any": ["Masimo"], "product_any": ["Rad-97"],
           "what": "Masimo 脉搏血氧设备召回/安全通告"}


class _LocalZone:
    """Run a block with the machine on another wall clock, the way the box is (CST = UTC+8)."""

    def __init__(self, zone: str):
        self.zone = zone
        self.previous = None

    def __enter__(self):
        self.previous = os.environ.get("TZ")
        os.environ["TZ"] = self.zone
        time.tzset()

    def __exit__(self, *_):
        if self.previous is None:
            os.environ.pop("TZ", None)
        else:
            os.environ["TZ"] = self.previous
        time.tzset()


def test_a_date_with_no_time_is_midnight_utc_not_midnight_here():
    """`"2024-02-20"` is the 20th. On a CST box it used to become the 19th, 16:00 UTC."""
    with _LocalZone("Asia/Shanghai"):
        assert _moment("2024-02-20") == datetime(2024, 2, 20, tzinfo=timezone.utc)
    assert _moment("2024-02-20T00:00:00Z") == datetime(2024, 2, 20, tzinfo=timezone.utc)


def test_the_printed_world_date_is_the_rows_own_date(tmp_path: Path):
    """A date-only `published_at` is read the same on every machine, and the world date says what the row says."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-21T00:00:00Z", "2024-02-20", "2024-02-20")])
    baseline = _baseline(tmp_path, [_MASIMO])

    with _LocalZone("Asia/Shanghai"):
        report = run(str(db), str(baseline))
    item = report["results"][0]

    assert item["world_date"] == "2024-02-20", "the row says 2024-02-20; a timezone must not rewrite that"
    assert item["latency_days"] == 1.0, "disclosed 02-20, observed 02-21 is one day on any wall clock"


def test_the_same_ledger_gives_the_same_latency_in_utc_and_in_cst(tmp_path: Path):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-21T00:00:00Z", "2024-02-20", "2024-02-20")])
    baseline = _baseline(tmp_path, [_MASIMO])

    with _LocalZone("UTC"):
        in_utc = run(str(db), str(baseline))["results"][0]
    with _LocalZone("Asia/Shanghai"):
        in_cst = run(str(db), str(baseline))["results"][0]

    assert in_utc["latency_days"] == in_cst["latency_days"]
    assert in_utc["world_date"] == in_cst["world_date"]


def test_an_observation_before_its_own_public_date_is_not_a_negative_latency(tmp_path: Path):
    """Observed 2024-02-25, published 2024-03-10: the dates contradict, so there is no number."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-03-10T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["found"] is True
    assert item["latency_days"] is None, "we cannot have discovered it before it was public"
    assert item["latency_basis"] is None
    assert item["latency_missing"] == "observed_before_disclosed"
    assert item["latency_conflict"]["disclosed_date"].startswith("2024-03-10")
    assert item["latency_conflict"]["seen_date"].startswith("2024-02-25")
    assert item["latency_conflict"]["disclosed_basis"] == "published_at"
    assert report["latency_inconsistent"] == 1
    assert report["latency_n"] == 0
    assert report["latency_median_days"] is None


def test_the_contradicting_row_is_named_and_counted_not_printed_as_a_number(tmp_path: Path, capsys):
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-03-10T00:00:00Z")])
    baseline = _baseline(tmp_path, [_MASIMO])

    assert main(["--db", str(db), "--baseline", str(baseline)]) == 0
    out = capsys.readouterr().out

    assert "时延 未核（观测 2024-02-25 早于公开日期 2024-03-10）" in out
    assert "时延 未核 1 条" in out, "an exclusion nobody is told about is a hidden number"
    assert "同事件时延中位数 -" not in out
    assert "-14.0" not in out


def test_a_contradicting_row_does_not_enter_the_median(tmp_path: Path):
    """The median is over **events**, so the sample is two of them: one measurable, one contradictory.

    Masimo answers with a 5.0-day discovery; Philips answers with a row observed 2024-02-25 and published
    2024-03-10 - worth −14.0 days, which used to be averaged in as if it were the fastest discovery here.
    """
    philips = {"id": "philips-trilogy-2024", "date": "2024-05-01", "kind": "safety_event",
               "company_any": ["Philips"], "product_any": ["Trilogy"], "what": "Philips Trilogy 召回"}
    db = _ledger(tmp_path, [
        # disclosed 2024-02-20, observed 2024-02-25 → 5.0 days
        ("obs-good", "openfda_recall", "Masimo Rad-97 recall",
         "2024-02-25T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z"),
        # observed 2024-02-25 but published 2024-03-10 → the two dates contradict
        ("obs-clash", "openfda_recall", "Philips Trilogy recall",
         "2024-02-25T00:00:00Z", "2024-02-25T00:00:00Z", "2024-03-10T00:00:00Z"),
    ])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO, philips])))

    assert report["same_event"] == 2, "both rows are dated inside ±90 days of the sample date"
    assert report["latency_n"] == 1, "only the measurable one counts"
    assert report["latency_median_days"] == 5.0, "one countable row, so the median is that row"
    assert report["latency_inconsistent"] == 1


def test_same_day_disclosure_and_observation_is_zero_days(tmp_path: Path):
    """A zero is a real measurement and must not be swept up with the contradictions."""
    db = _ledger(tmp_path, [("obs-1", "openfda_recall", "Masimo Rad-97 recall",
                             "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z", "2024-02-20T00:00:00Z")])
    report = run(str(db), str(_baseline(tmp_path, [_MASIMO])))
    item = report["results"][0]

    assert item["latency_days"] == 0.0
    assert item["latency_missing"] is None
    assert item["latency_conflict"] is None
    assert report["latency_inconsistent"] == 0
    assert report["latency_median_days"] == 0.0
