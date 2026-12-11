"""R35: does a source still supply, judged against its own rhythm rather than a fixed 48 hours?

The naive rule ("nothing new in 48 h means broken") reports every weekly-refresh source as a failure, and a metric
that cries wolf twice gets ignored forever. So the limit is derived from the source itself:

    expected_gap = median gap, in days, between the days on which the source produced something new
    silent       = days_since_last_new > max(2 days, 3 × expected_gap)

Measured 2026-12-11 on 82,839 observations: `openfda_recall` refreshes every ~8 days, so its 6.2 quiet days are
normal (SLOW); `draeger_official` had been quiet 24.1 days, which is not.

The first version got one thing backwards and the test below pins the fix: a source with **no cadence data** was
given `silent_after = None`, so it could never be SILENT - the less we knew about a source, the safer it looked.
`draeger_official` at 24.1 days was reported SLOW. Unknown cadence now falls back to a conservative default week,
marked `*` in the output so the reader knows the limit was not measured.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.throughput import DEFAULT_GAP_DAYS, KNOWN_SILENT, measure

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)


def _db(path: Path, rows: list[tuple[str, datetime]]) -> str:
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.executemany(
        "INSERT INTO observation VALUES (?,?)",
        [(source, moment.isoformat()) for source, moment in rows])
    connection.commit()
    connection.close()
    return str(path)


def _row(report: dict, source: str) -> dict:
    return next(item for item in report["rows"] if item["source"] == source)


def test_a_daily_source_is_supplying(tmp_path: Path):
    rows = [("daily", NOW - timedelta(days=day)) for day in range(10)]
    report = measure(_db(tmp_path / "r.db", rows), now=NOW)
    assert _row(report, "daily")["verdict"] == "SUPPLYING"
    assert _row(report, "daily")["expected_gap_days"] == 1.0


def test_a_weekly_source_quiet_for_six_days_is_not_a_failure(tmp_path: Path):
    """The 48-hour rule would call this broken; its own cadence says it is normal."""
    rows = [("weekly", NOW - timedelta(days=day)) for day in (6, 13, 20, 27)]
    report = measure(_db(tmp_path / "r.db", rows), now=NOW)
    row = _row(report, "weekly")
    assert row["expected_gap_days"] == 7.0
    assert row["verdict"] == "SLOW", "quiet, but inside its own rhythm"


def test_a_source_quiet_beyond_three_times_its_rhythm_is_silent(tmp_path: Path):
    rows = [("daily", NOW - timedelta(days=day)) for day in (5, 6, 7, 8, 9, 10)]
    report = measure(_db(tmp_path / "r.db", rows), now=NOW)
    assert _row(report, "daily")["verdict"] == "SILENT"


def test_unknown_cadence_uses_the_conservative_default_not_none(tmp_path: Path):
    """The first version gave no cadence -> no limit -> never SILENT, so the least-known source looked safest."""
    rows = [("bare", NOW - timedelta(days=24))]
    report = measure(_db(tmp_path / "r.db", rows), now=NOW)
    row = _row(report, "bare")
    assert row["gap_is_default"] is True
    assert row["expected_gap_days"] == DEFAULT_GAP_DAYS
    assert row["silent_after_days"] == 3 * DEFAULT_GAP_DAYS
    assert row["verdict"] == "SILENT", "24 days quiet must not be excused for lack of history"


def test_a_snapshot_source_is_not_judged_by_daily_supply(tmp_path: Path):
    rows = [("openfda_device", NOW - timedelta(days=30)),
            ("openfda_device", NOW - timedelta(days=3))]
    report = measure(_db(tmp_path / "r.db", rows), now=NOW)
    assert _row(report, "openfda_device")["verdict"] == "SNAPSHOT"


def test_an_empty_ledger_reports_no_sources_rather_than_an_error(tmp_path: Path):
    report = measure(_db(tmp_path / "r.db", []), now=NOW)
    assert report["sources"] == 0
    assert report["silent"] == []
