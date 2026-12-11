"""R36: a silent source is a check, and the difference between "declared dark" and "went dark" is the whole value.

R35 built the supply measurement; R34 taught the lesson that a table nobody reads is not a control. This is the
same rule as a health check, plus the one distinction that decides whether the alarm is useful:

* **FAIL (MAJOR)** - a source is silent and nothing explains it. That is a surprise and must page.
* **WARN** - silent but declared in `KNOWN_SILENT` with a written reason and a review date. Two vendor sites answer
  403 to everything we send (DRÄGER dark since 2026-11-17, Philips since 2026-11-30). Reporting them as health
  would be a lie; reporting them as FAIL every night buries the next real alarm. So: visible, counted, reasoned,
  and scheduled for a decision.

The exemption is a **declaration**, not a hiding place: those sources still appear in the measurement rows, and the
check names them with their reason.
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


def _ledger(root: Path, rows: list[tuple[str, datetime]]) -> _Ledger:
    db = root / "radar.db"
    connection = sqlite3.connect(db)
    connection.execute("CREATE TABLE observation (source TEXT, first_observed_at TEXT)")
    connection.executemany("INSERT INTO observation VALUES (?,?)",
                           [(source, moment.isoformat()) for source, moment in rows])
    connection.commit()
    connection.close()
    return _Ledger(db)


def test_every_source_supplying_is_a_pass(tmp_path: Path):
    rows = [(f"src{i}", NOW - timedelta(hours=6)) for i in range(3)]
    check = _source_throughput(_ledger(tmp_path, rows), NOW)
    assert check["id"] == "source_throughput"
    assert check["status"] == PASS
    assert "within their own rhythm" in check["detail"]


def test_an_undeclared_silent_source_fails(tmp_path: Path):
    rows = [("daily_feed", NOW - timedelta(days=day)) for day in (6, 7, 8, 9, 10)]
    check = _source_throughput(_ledger(tmp_path, rows), NOW)
    assert check["status"] == FAIL
    assert check["severity"] == SEVERITY_MAJOR
    assert "without a declared reason" in check["detail"]
    assert "daily_feed" in check["detail"]
    assert check["observed"]["unexpected"] == ["daily_feed"]


def test_a_declared_silent_source_warns_and_states_its_reason(tmp_path: Path):
    declared = next(iter(KNOWN_SILENT))
    rows = [(declared, NOW - timedelta(days=40))]
    check = _source_throughput(_ledger(tmp_path, rows), NOW)
    assert check["status"] == WARN
    assert check["severity"] == SEVERITY_MINOR
    assert declared in check["detail"]
    assert KNOWN_SILENT[declared]["reason"][:8] in check["detail"]


def test_a_declared_source_is_still_reported_not_hidden(tmp_path: Path):
    """An exemption must not remove the source from the measurement - it only changes the verdict."""
    declared = next(iter(KNOWN_SILENT))
    rows = [(declared, NOW - timedelta(days=40)), ("healthy", NOW - timedelta(hours=2))]
    check = _source_throughput(_ledger(tmp_path, rows), NOW)
    assert declared in check["detail"]
    assert check["observed"]["sources"] == 2


def test_silent_declared_plus_silent_undeclared_still_fails(tmp_path: Path):
    declared = next(iter(KNOWN_SILENT))
    rows = [
        (declared, NOW - timedelta(days=40)),
        ("mystery", NOW - timedelta(days=5)),
        ("mystery", NOW - timedelta(days=6)),
        ("mystery", NOW - timedelta(days=7)),
        ("mystery", NOW - timedelta(days=8)),
    ]
    check = _source_throughput(_ledger(tmp_path, rows), NOW)
    assert check["status"] == FAIL, "one unexplained silence outweighs one explained one"
    assert "mystery" in check["detail"]


def test_an_unreadable_ledger_is_unknown_not_pass(tmp_path: Path):
    check = _source_throughput(_Ledger(tmp_path / "missing.db"), NOW)
    assert check["status"] == UNDETERMINED
    assert "nothing is claimed" in check["detail"]
