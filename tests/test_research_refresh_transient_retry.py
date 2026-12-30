"""Bounded SQLite retries for research-refresh: transient errors recover, persistent/schema errors do not."""
from __future__ import annotations

import sqlite3

import pytest

from medradar.radar import research


def _seed(tmp_path):
    db = tmp_path / "radar.db"
    research.ensure_research_tables(db)
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO research_report(report_id,kind,subject,title,generated_at,sections,"
        "facts_count,gaps_count,evidence_count) VALUES(?,?,?,?,?,?,?,?,?)",
        ("device:K260821:old", "device", "K260821", "old", "2026-12-01T00:00:00+00:00", "[]", 0, 0, 0))
    con.commit()
    con.close()
    return db


def _record(subject, title=""):
    return research.ResearchRecord(subject=subject, title=title,
                                    sections=[research.Section("specs", "技术参数", "present", ["ok"], [], "")])


def test_transient_sqlite_error_recovers_same_refresh_item_with_bounded_delays(tmp_path, monkeypatch):
    db = _seed(tmp_path)
    calls, sleeps = [], []

    def flaky(radar_db, reference_db, subject, *, title=""):
        calls.append(subject)
        if len(calls) <= 2:
            raise sqlite3.OperationalError("unable to open database file")
        return _record(subject, title)

    monkeypatch.setattr(research, "research_subject", flaky)
    monkeypatch.setattr(research.time, "sleep", lambda delay: sleeps.append(delay))
    stats = research.refresh_reports(db, "unused.db", limit=10, oldest_first=True)
    assert stats["candidates"] == 1 and stats["regenerated"] == 1 and stats["failed"] == 0
    assert stats["transient_retries"] == 2 and len(calls) == 3
    assert sleeps == [0.25, 0.75]
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM research_report WHERE subject='K260821'").fetchone()[0] == 2
    con.close()


def test_transient_error_after_old_budget_recovers_with_extended_schedule(tmp_path, monkeypatch):
    db = _seed(tmp_path)
    calls, sleeps = [], []

    def briefly_unavailable(radar_db, reference_db, subject, *, title=""):
        calls.append(subject)
        if len(calls) <= 4:  # old schedule gave up after 2.1 s / four attempts
            raise sqlite3.OperationalError("unable to open database file")
        return _record(subject, title)

    monkeypatch.setattr(research, "research_subject", briefly_unavailable)
    monkeypatch.setattr(research.time, "sleep", lambda delay: sleeps.append(delay))
    stats = research.refresh_reports(db, "unused.db", limit=10, oldest_first=True)
    assert stats["regenerated"] == 1 and stats["failed"] == 0
    assert stats["transient_retries"] == 4 and len(calls) == 5
    assert sleeps == [0.25, 0.75, 1.5, 3.0]
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM research_report WHERE subject='K260821'").fetchone()[0] == 2
    con.close()


def test_persistent_transient_error_exhausts_five_retries_then_is_reported(tmp_path, monkeypatch):
    db = _seed(tmp_path)
    calls, sleeps = [], []

    def locked(radar_db, reference_db, subject, *, title=""):
        calls.append(subject)
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(research, "research_subject", locked)
    monkeypatch.setattr(research.time, "sleep", lambda delay: sleeps.append(delay))
    stats = research.refresh_reports(db, "unused.db", limit=10, oldest_first=True)
    assert stats["regenerated"] == 0 and stats["failed"] == 1
    assert stats["transient_retries"] == 5 and len(calls) == 6
    assert sleeps == [0.25, 0.75, 1.5, 3.0, 6.0]
    assert stats["items"] == [{"subject": "K260821",
                               "error": "OperationalError: database is locked"}]
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM research_report WHERE subject='K260821'").fetchone()[0] == 1
    con.close()


@pytest.mark.parametrize("message", ["no such column: missing_column", "malformed SQL payload"])
def test_non_transient_error_is_not_retried(tmp_path, monkeypatch, message):
    db = _seed(tmp_path)
    calls, sleeps = [], []

    def broken(radar_db, reference_db, subject, *, title=""):
        calls.append(subject)
        raise sqlite3.OperationalError(message)

    monkeypatch.setattr(research, "research_subject", broken)
    monkeypatch.setattr(research.time, "sleep", lambda delay: sleeps.append(delay))
    stats = research.refresh_reports(db, "unused.db", limit=10, oldest_first=True)
    assert stats["regenerated"] == 0 and stats["failed"] == 1 and stats["transient_retries"] == 0
    assert len(calls) == 1 and sleeps == []
    assert stats["items"] == [{"subject": "K260821", "error": f"OperationalError: {message}"}]
