"""R36/R38: a silent source is a check, and four states decide whether the alarm is worth ringing.

R35 built the supply measurement; R34 taught that a table nobody reads is not a control. This is the same rule as a
health check, plus the distinctions that decide whether the alarm is useful:

* **FAIL (MAJOR)** - a source is silent with a *failing* fetch, or enabled and never ran. A surprise worth a page.
* **WARN** - silent but declared in `KNOWN_SILENT` with a written reason and review date; or a measurement gap
  (`EVENTS-ONLY`, `UNTRACKED`) where the data flows but the metric cannot judge it.
* **UPSTREAM-QUIET / PASS** - silent because the fetch succeeded recently with no failures: the publisher had
  nothing new. Reporting that as broken is how an alarm becomes noise.

Since R38 the measurement reads `source_state` and `intel_event` as well, so these fixtures carry a state row for
every observing source - an observation with no state row is itself a gap (`UNTRACKED`) and would (correctly) warn.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

from medradar.radar.health import (
    FAIL, PASS, SEVERITY_MAJOR, SEVERITY_MINOR, UNDETERMINED, WARN, _source_throughput)
from medradar.radar.throughput import KNOWN_SILENT

NOW = datetime(2026, 12, 11, 3, 0, tzinfo=timezone.utc)


class _Ledger:
    def __init__(self, path: Path) -> None:
        self.path = path


def _ledger(root: Path, rows: list[tuple[str, datetime]], *,
            failing: set[str] | None = None) -> _Ledger:
    """`failing` names the sources whose fetch is broken; everything else fetches fine."""
    failing = failing or set()
    db = root / "radar.db"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT,"
                       " consecutive_failures INTEGER, last_success_check_at TEXT, first_success_at TEXT)")
    connection.execute("CREATE TABLE intel_event (source_id TEXT, event_id TEXT)")
    connection.executemany("INSERT INTO observation VALUES (?,?)",
                           [(source, moment.isoformat()) for source, moment in rows])
    for source in {source for source, _ in rows}:
        broken = source in failing
        connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?)",
                           (source, "BLOCKED" if broken else "ENABLED", 12 if broken else 0,
                            (NOW - timedelta(days=20 if broken else 0)).isoformat(),
                            (NOW - timedelta(days=30)).isoformat()))
    connection.commit()
    connection.close()
    return _Ledger(db)


def test_every_source_supplying_is_a_pass(tmp_path: Path):
    rows = [(f"src{i}", NOW - timedelta(hours=6)) for i in range(3)]
    check = _source_throughput(_ledger(tmp_path, rows), NOW)
    assert check["id"] == "source_throughput"
    assert check["status"] == PASS
    assert "within their own rhythm" in check["detail"]


def test_an_undeclared_silent_source_whose_fetch_fails_fails(tmp_path: Path):
    rows = [("daily_feed", NOW - timedelta(days=day)) for day in (6, 7, 8, 9, 10)]
    check = _source_throughput(_ledger(tmp_path, rows, failing={"daily_feed"}), NOW)
    assert check["status"] == FAIL
    assert check["severity"] == SEVERITY_MAJOR
    assert "without a declared reason" in check["detail"]
    assert "daily_feed" in check["detail"]


def test_a_silent_source_with_a_healthy_fetch_is_not_a_failure(tmp_path: Path):
    """UPSTREAM-QUIET: the publisher had nothing new. Calling that broken is how an alarm becomes noise."""
    rows = [("publisher", NOW - timedelta(days=day)) for day in (6, 7, 8, 9, 10)]
    check = _source_throughput(_ledger(tmp_path, rows), NOW)
    assert check["status"] == PASS
    assert "within their own rhythm" in check["detail"]


def test_a_declared_silent_source_warns_and_states_its_reason(tmp_path: Path):
    declared = next(iter(KNOWN_SILENT))
    rows = [(declared, NOW - timedelta(days=40))]
    check = _source_throughput(_ledger(tmp_path, rows, failing={declared}), NOW)
    assert check["status"] == WARN
    assert check["severity"] == SEVERITY_MINOR
    assert declared in check["detail"]
    assert KNOWN_SILENT[declared]["reason"][:8] in check["detail"]


def test_a_declared_source_is_still_reported_not_hidden(tmp_path: Path):
    """An exemption must not remove the source from the measurement - it only changes the verdict."""
    declared = next(iter(KNOWN_SILENT))
    rows = [(declared, NOW - timedelta(days=40)), ("healthy", NOW - timedelta(hours=2))]
    check = _source_throughput(_ledger(tmp_path, rows, failing={declared}), NOW)
    assert declared in check["detail"]
    assert check["observed"]["sources"] == 2


def test_a_source_that_never_ran_fails_when_it_is_enabled(tmp_path: Path):
    """R38: gehealthcare_official was on the list, never once successful, and invisible in the table."""
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT,"
                       " consecutive_failures INTEGER, last_success_check_at TEXT, first_success_at TEXT,"
                       " enabled INTEGER)")
    connection.execute("CREATE TABLE intel_event (source_id TEXT, event_id TEXT)")
    connection.execute("INSERT INTO observation VALUES (?,?)", ("fine", NOW.isoformat()))
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("fine", "ENABLED", 0, NOW.isoformat(), NOW.isoformat(), 1))
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("ghost", "ENABLED", 0, None, None, 1))
    connection.commit()
    connection.close()
    check = _source_throughput(_Ledger(db), NOW)
    assert check["status"] == FAIL
    assert "never produced anything" in check["detail"]
    assert check["observed"]["never_ran"] == ["ghost"]


def test_a_never_ran_source_that_is_disabled_is_parked_not_failed(tmp_path: Path):
    """A disabled, never-run source is parked on purpose; it is reported and counted, not failed."""
    db = tmp_path / "radar.db"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.execute("CREATE TABLE source_state (source_id TEXT, access_state TEXT,"
                       " consecutive_failures INTEGER, last_success_check_at TEXT, first_success_at TEXT,"
                       " enabled INTEGER)")
    connection.execute("CREATE TABLE intel_event (source_id TEXT, event_id TEXT)")
    connection.execute("INSERT INTO observation VALUES (?,?)", ("fine", NOW.isoformat()))
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("fine", "ENABLED", 0, NOW.isoformat(), NOW.isoformat(), 1))
    connection.execute("INSERT INTO source_state VALUES (?,?,?,?,?,?)",
                       ("parked", "BLOCKED", 0, None, None, 0))
    connection.commit()
    connection.close()
    check = _source_throughput(_Ledger(db), NOW)
    assert check["status"] == WARN
    assert "parked" in check["detail"]


def test_an_unreadable_ledger_is_unknown_not_pass(tmp_path: Path):
    check = _source_throughput(_Ledger(tmp_path / "missing.db"), NOW)
    assert check["status"] == UNDETERMINED
    assert "nothing is claimed" in check["detail"]
