"""SQLite retry boundaries and honest process exit status for a failed research batch."""
from __future__ import annotations

import json
import sqlite3
from types import SimpleNamespace

from medradar.radar import cli, research_queue
from medradar.radar.research import PRESENT, ResearchRecord, _section


def _queued(tmp_path):
    db = tmp_path / "radar.db"
    research_queue.heartbeat(str(db), "test-node")
    queued = research_queue.enqueue(str(db), kind="event_research", subject="ev_retry",
                                    label="Retry Fixture", priority=80, payload={"event_id": "ev_retry"})
    assert queued.ok and queued.reason == "queued"
    return db


def _args(tmp_path):
    return SimpleNamespace(data_dir=str(tmp_path), reference=str(tmp_path / "unused-reference.db"),
                           limit=1, node="test-node", json=False)


def _record(subject: str = "ev_retry") -> ResearchRecord:
    return ResearchRecord(subject=subject, title="Retry Fixture", sections=[
        _section("event", "事件事实", PRESENT, facts=["fixture fact"],
                 evidence=[{"table": "intel_event", "key": subject}])
    ])


def _task(db, task_id="event_research:ev_retry:live"):
    con = sqlite3.connect(str(db))
    con.row_factory = sqlite3.Row
    try:
        return dict(con.execute("SELECT * FROM research_task WHERE task_id=?", (task_id,)).fetchone())
    finally:
        con.close()


def test_transient_sqlite_open_error_retries_same_task_without_spending_attempt(tmp_path, monkeypatch, capsys):
    db = _queued(tmp_path)
    calls = {"n": 0}

    def transient_then_ok(*args, **kwargs):
        calls["n"] += 1
        if calls["n"] <= 2:
            raise sqlite3.OperationalError("unable to open database file")
        return _record()

    monkeypatch.setattr(cli, "event_research", transient_then_ok)
    monkeypatch.setattr(cli, "_RESEARCH_RETRY_DELAYS", (0.0, 0.0, 0.0))
    assert cli.cmd_research_run(_args(tmp_path)) == 0
    assert calls["n"] == 3
    task = _task(db)
    assert task["state"] == "DONE"
    assert task["attempts"] == 1, "short infrastructure retries must not consume the three-attempt task budget"
    assert task["last_error"] is None and task["lease_owner"] is None
    assert '"facts": 1' in task["result"]
    out = capsys.readouterr().out
    assert out.count("SQLite瞬时错误，原任务退避重试") == 2
    con = sqlite3.connect(str(db))
    try:
        assert con.execute("SELECT count(*) FROM research_report WHERE task_id=?", (task["task_id"],)).fetchone()[0] == 1
    finally:
        con.close()


def test_non_transient_sqlite_error_keeps_fail_fast_and_is_not_retried(tmp_path, monkeypatch, capsys):
    db = _queued(tmp_path)
    calls = {"n": 0}

    def broken_schema(*args, **kwargs):
        calls["n"] += 1
        raise sqlite3.OperationalError("no such column: definitely_missing")

    monkeypatch.setattr(cli, "event_research", broken_schema)
    monkeypatch.setattr(cli, "_RESEARCH_RETRY_DELAYS", (0.0, 0.0, 0.0))
    assert cli.cmd_research_run(_args(tmp_path)) == 1
    assert calls["n"] == 1
    task = _task(db)
    assert task["state"] == "PENDING" and task["attempts"] == 1
    assert task["last_error"] == "OperationalError: no such column: definitely_missing"
    out = capsys.readouterr().out
    assert "失败即停" in out and "退避重试" not in out


def test_persistent_transient_error_exhausts_only_short_retries_then_reports_pending(tmp_path, monkeypatch, capsys):
    db = _queued(tmp_path)
    calls = {"n": 0}

    def always_closed(*args, **kwargs):
        calls["n"] += 1
        raise sqlite3.OperationalError("unable to open database file")

    monkeypatch.setattr(cli, "event_research", always_closed)
    monkeypatch.setattr(cli, "_RESEARCH_RETRY_DELAYS", (0.0, 0.0, 0.0))
    assert cli.cmd_research_run(_args(tmp_path)) == 1
    assert calls["n"] == 4, "one claimed attempt plus three short retries"
    task = _task(db)
    assert task["state"] == "PENDING" and task["attempts"] == 1
    assert task["last_error"] == "OperationalError: unable to open database file"
    out = capsys.readouterr().out
    assert out.count("SQLite瞬时错误，原任务退避重试") == 3
    assert "失败即停" in out


def test_failed_research_run_json_still_emits_structured_result_and_nonzero_exit(tmp_path, monkeypatch, capsys):
    db = _queued(tmp_path)

    def broken_schema(*args, **kwargs):
        raise sqlite3.OperationalError("no such column: definitely_missing")

    monkeypatch.setattr(cli, "event_research", broken_schema)
    monkeypatch.setattr(cli, "_RESEARCH_RETRY_DELAYS", (0.0, 0.0, 0.0))
    args = _args(tmp_path)
    args.json = True
    assert cli.cmd_research_run(args) == 1
    out = capsys.readouterr().out
    assert "失败即停" in out
    payload = json.loads(out[out.index("{"):])
    assert payload["reports"] == [{"subject": "ev_retry",
                                   "error": "OperationalError: no such column: definitely_missing"}]
    assert payload["backlog"]["by_state"] == {"PENDING": 1}
    task = _task(db)
    assert task["state"] == "PENDING" and task["attempts"] == 1 and task["last_error"]
