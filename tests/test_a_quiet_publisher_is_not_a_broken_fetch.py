"""R36: 'publisher has nothing new' must not read the same as 'our fetch stopped working'.

The distinction was forced by data, not by taste. Measured 2026-12-11 on the production ledger:

    draeger_official   access_state BLOCKED, 567 consecutive failures, last success 2026-11-19, 403 today
    philips_official   access_state ENABLED, 0 failures, last success 2026-12-10, site answers 301 -> 200

Both were reported SILENT by R35's classifier, which only looked at observations. For Draeger that is right; for
Philips it is a false alarm - the fetcher works, the publisher simply published nothing since 2026-11-30. An alarm
that fires on a healthy source teaches people to ignore the alarm.

So the measurement now reads `source_state` as well, and a source with zero consecutive failures and a success in
the last two days becomes **UPSTREAM-QUIET** instead of SILENT. It is still reported (nothing is hidden), it just
stops claiming the pipeline is broken when it is not.

Known limitation, written down rather than papered over: a source whose page structure changed would fetch
"successfully" while parsing nothing, and would look UPSTREAM-QUIET. `upstream_lag` (R34) covers that case for the
four FDA endpoints; for the rest, silence plus a healthy fetch is worth a look, not a page.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.throughput import measure

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)


def _ledger(path: Path, *, source: str, days: list[int], fetch: tuple[str, int, int] | None) -> str:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT,"
                       " consecutive_failures INTEGER, last_success_check_at TEXT,"
                       " first_success_at TEXT)")
    connection.executemany("INSERT INTO observation VALUES (?,?)",
                           [(source, (NOW - timedelta(days=day)).isoformat()) for day in days])
    if fetch is not None:
        state, failures, success_days_ago = fetch
        connection.execute(
            "INSERT INTO source_state (source_id, access_state, consecutive_failures,"
            " last_success_check_at, first_success_at) VALUES (?,?,?,?,?)",
            (source, state, failures, (NOW - timedelta(days=success_days_ago)).isoformat(),
             (NOW - timedelta(days=30)).isoformat()))
    connection.commit()
    connection.close()
    return str(path)


def _row(report: dict, source: str) -> dict:
    return next(item for item in report["rows"] if item["source"] == source)


def test_a_healthy_fetch_with_nothing_new_is_upstream_quiet(tmp_path: Path):
    db = _ledger(tmp_path / "r.db", source="publisher", days=list(range(4, 11)),
                 fetch=("ENABLED", 0, 1))
    report = measure(db, now=NOW)
    row = _row(report, "publisher")
    assert row["fetch_ok"] is True
    assert row["verdict"] == "UPSTREAM-QUIET"
    assert report["upstream_quiet"] == ["publisher"]
    assert "publisher" not in report["silent"]


def test_a_failing_fetch_with_nothing_new_is_silent(tmp_path: Path):
    db = _ledger(tmp_path / "r.db", source="blocked", days=list(range(4, 11)),
                 fetch=("BLOCKED", 567, 25))
    report = measure(db, now=NOW)
    row = _row(report, "blocked")
    assert row["fetch_ok"] is False
    assert row["verdict"] == "SILENT"
    assert report["silent"] == ["blocked"]


def test_no_source_state_row_leaves_the_fetch_state_unknown_not_quiet(tmp_path: Path):
    """An older ledger may have no `source_state` entry; unknown must not be reported as healthy."""
    db = _ledger(tmp_path / "r.db", source="orphan", days=list(range(4, 11)), fetch=None)
    row = _row(measure(db, now=NOW), "orphan")
    assert row["fetch_ok"] is False
    assert row["verdict"] == "SILENT"


def test_a_quiet_source_is_still_listed_so_nothing_is_hidden(tmp_path: Path):
    db = _ledger(tmp_path / "r.db", source="publisher", days=list(range(4, 11)),
                 fetch=("ENABLED", 0, 1))
    report = measure(db, now=NOW)
    assert any(item["source"] == "publisher" for item in report["rows"])
