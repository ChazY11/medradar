"""R43: a declared cadence is a promise; `sync_run` is what actually happened.

R42 split ingestion lag (new records 20.81 h, catch-up 849 h) and left a question: where do the 20 hours go? The
first attempt measured the gap between **observation arrival times**, which is wrong twice over - a bulk-loading
source writes one batch a day and looks like it ran once, and a run that finds nothing new leaves no trace at all.
`sync_run` records every run, so only it can answer "how often does this actually run".

Measured 2026-12-11:

    openfda_recall   declared 2 h   actual 24 h    (21 runs)  -> UNDER-RUN, 12x
    openfda_maude    declared 2 h   actual 305 h   (2 runs)   -> not judged, too few samples
    crossref         declared 12 h  actual 12.1 h  (51 runs)  -> OK
    pubmed           declared 6 h   actual 6.1 h   (60 runs)  -> OK

The tests pin the two ways this table could lie: judging on two data points (a gap between two points is a
coincidence, not a rhythm) and quietly reporting a ratio for a source nobody measured.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.ops.cadence_audit import MIN_RUNS_TO_JUDGE, audit

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)


def _db(path: Path, *, source: str, declared: float | None, runs: list[timedelta]) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE source_state (source_id TEXT, cadence_hours REAL)")
    connection.execute("CREATE TABLE sync_run (source TEXT, started_at TEXT)")
    if declared is not None:
        connection.execute("INSERT INTO source_state VALUES (?,?)", (source, declared))
    connection.executemany("INSERT INTO sync_run VALUES (?,?)",
                           [(source, (NOW - offset).isoformat()) for offset in runs])
    connection.commit()
    connection.close()
    return str(path)


def _row(report: dict, source: str) -> dict:
    return next(item for item in report["rows"] if item["source"] == source)


def test_a_source_running_sparser_than_declared_is_under_run(tmp_path: Path):
    hourly = [timedelta(hours=24 * hour) for hour in range(4)]
    db = _db(tmp_path / "r.db", source="recall", declared=2.0, runs=hourly)
    report = audit(db)
    row = _row(report, "recall")
    assert row["verdict"] == "UNDER-RUN"
    assert row["actual_hours"] == 24.0
    assert row["ratio"] == 12.0
    assert report["under_run"] == ["recall"]


def test_a_source_matching_its_declaration_is_ok(tmp_path: Path):
    runs = [timedelta(hours=6 * n) for n in range(5)]
    row = _row(audit(_db(tmp_path / "r.db", source="pubmed", declared=6.0, runs=runs)), "pubmed")
    assert row["verdict"] == "OK"
    assert row["ratio"] == 1.0


def test_two_runs_are_not_enough_to_call_it_a_rhythm(tmp_path: Path):
    """`openfda_maude` had two runs and would have been reported at 305 h / 152x."""
    runs = [timedelta(hours=0), timedelta(hours=305)]
    report = audit(_db(tmp_path / "r.db", source="maude", declared=2.0, runs=runs))
    row = _row(report, "maude")
    assert row["verdict"] == "UNKNOWN"
    assert "maude" in report["unjudgeable"]
    assert report["under_run"] == []
    assert MIN_RUNS_TO_JUDGE == 3


def test_a_source_without_a_declared_cadence_is_unknown_not_ok(tmp_path: Path):
    runs = [timedelta(hours=12 * n) for n in range(4)]
    row = _row(audit(_db(tmp_path / "r.db", source="who", declared=None, runs=runs)), "who")
    assert row["verdict"] == "UNKNOWN"
    assert row["declared_hours"] is None


def test_the_ratio_is_none_rather_than_dividing_by_zero(tmp_path: Path):
    runs = [timedelta(hours=12 * n) for n in range(4)]
    row = _row(audit(_db(tmp_path / "r.db", source="who", declared=0, runs=runs)), "who")
    assert row["ratio"] is None
