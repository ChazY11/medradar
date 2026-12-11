"""R38: three kinds of hole the supply table used to hide by omission.

Measured 2026-12-11 on the production ledger, the table listed 22 sources and was missing three different blanks:

    gehealthcare_official   in source_state, BLOCKED, enabled=0, never succeeded, 0 observations
                            -> did not appear in the table at all
    openfda_510k            state ENABLED, success an hour ago, 0 observations, **326 events**
                            -> writes events without touching the observation ledger
    epo_publication_server  121 observations, **no source_state row**
                            -> nothing tracks whether it still works

A table that omits these is a coverage claim nobody can check, and "we have 22 sources" quietly meant "22 sources
that happen to write observations". The measurement now enumerates the **union** of tracked and observing sources
and gives each blank its own verdict:

    NEVER-RAN    tracked, never succeeded, nothing produced - we are claiming a source we never had
    EVENTS-ONLY  produces events but no observations, so observation-based supply cannot judge it
    UNTRACKED    produces observations with no state row - nothing knows whether it still works

Why separate verdicts and not one "other": each needs a different action. NEVER-RAN is a decision (fix it or drop
it from the list); EVENTS-ONLY is a measurement gap (the source works, the metric cannot see it); UNTRACKED is a
bookkeeping gap (add the state row). Collapsing them into "misc" would hide which is which - which is the same
mistake as the omission itself.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.throughput import measure

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)


def _db(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT,"
                       " consecutive_failures INTEGER, last_success_check_at TEXT, first_success_at TEXT,"
                       " enabled INTEGER)")
    connection.execute("CREATE TABLE intel_event (source_id TEXT, event_id TEXT)")
    return connection


def _row(report: dict, source: str) -> dict:
    return next(item for item in report["rows"] if item["source"] == source)


def test_a_tracked_source_that_never_succeeded_is_never_ran(tmp_path: Path):
    """gehealthcare_official: BLOCKED, enabled=0, no first_success, no observations - absent from the old table."""
    connection = _db(tmp_path / "r.db")
    connection.execute("INSERT INTO source_state (source_id, access_state, consecutive_failures, last_success_check_at, first_success_at) VALUES (?,?,?,?,?)", ("ghost", "BLOCKED", 0, None, None))
    connection.commit()
    connection.close()
    report = measure(str(tmp_path / "r.db"), now=NOW)
    assert _row(report, "ghost")["verdict"] == "NEVER-RAN"
    assert report["never_ran"] == ["ghost"]


def test_a_source_with_events_but_no_observations_is_events_only(tmp_path: Path):
    """openfda_510k: 326 events, zero observations - the biggest regulatory source was not in the table."""
    connection = _db(tmp_path / "r.db")
    connection.execute("INSERT INTO source_state (source_id, access_state, consecutive_failures, last_success_check_at, first_success_at) VALUES (?,?,?,?,?)",
                       ("openfda_510k", "ENABLED", 0, (NOW - timedelta(hours=1)).isoformat(),
                        (NOW - timedelta(days=3)).isoformat()))
    connection.executemany("INSERT INTO intel_event VALUES (?,?)",
                           [("openfda_510k", "e1"), ("openfda_510k", "e2")])
    connection.commit()
    connection.close()
    row = _row(measure(str(tmp_path / "r.db"), now=NOW), "openfda_510k")
    assert row["verdict"] == "EVENTS-ONLY"
    assert row["events"] == 2
    assert row["observations"] == 0


def test_observations_without_a_state_row_are_untracked(tmp_path: Path):
    """epo_publication_server: 121 observations and no `source_state` row - nothing knows if it still works."""
    connection = _db(tmp_path / "r.db")
    connection.execute("INSERT INTO observation VALUES (?,?)",
                       ("epo_publication_server", (NOW - timedelta(hours=3)).isoformat()))
    connection.commit()
    connection.close()
    report = measure(str(tmp_path / "r.db"), now=NOW)
    assert _row(report, "epo_publication_server")["tracked"] is False
    assert "epo_publication_server" in report["untracked"]


def test_the_table_is_the_union_not_just_the_observers(tmp_path: Path):
    connection = _db(tmp_path / "r.db")
    connection.execute("INSERT INTO observation VALUES (?,?)", ("sees", (NOW - timedelta(hours=1)).isoformat()))
    connection.execute("INSERT INTO source_state (source_id, access_state, consecutive_failures, last_success_check_at, first_success_at) VALUES (?,?,?,?,?)", ("ghost", "BLOCKED", 0, None, None))
    connection.commit()
    connection.close()
    report = measure(str(tmp_path / "r.db"), now=NOW)
    assert {row["source"] for row in report["rows"]} == {"sees", "ghost"}


def test_a_source_with_no_days_since_new_does_not_break_the_sort(tmp_path: Path):
    """A never-run source has no `days_since_new`; sorting on None raised TypeError before this test existed."""
    connection = _db(tmp_path / "r.db")
    connection.execute("INSERT INTO observation VALUES (?,?)", ("sees", (NOW - timedelta(days=4)).isoformat()))
    connection.execute("INSERT INTO source_state (source_id, access_state, consecutive_failures, last_success_check_at, first_success_at) VALUES (?,?,?,?,?)", ("ghost", "BLOCKED", 0, None, None))
    connection.commit()
    connection.close()
    rows = measure(str(tmp_path / "r.db"), now=NOW)["rows"]
    assert rows[-1]["source"] == "ghost", "unknown recency sorts last, not first"
