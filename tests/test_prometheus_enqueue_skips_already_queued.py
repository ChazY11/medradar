"""PROMETHEUS F-005: research-enqueue limit counted already-queued subjects (2026-12-17).

Production shape: candidates(limit=400, days=90) returned the same top 400 every run;
research-enqueue rejected all 400 as already_queued, so the remaining 68 of 534 addressable
subjects never received a task. The limit must count NEW candidates, not subjects that are
already in the queue.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone

from medradar.radar import cli, research_queue
from medradar.radar.research_tasks import candidates


def _ledger(tmp_path, n=3):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " event_date TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " entities_json TEXT, evidence_json TEXT, source_id TEXT)")
    day = (datetime.now(timezone.utc) - timedelta(days=1)).date().isoformat()
    rows = [(f"e{i}", "regulatory_approval", f"Acme gets 510(k) clearance K26000{i}", "", day, day,
             0.9 - i * 0.1, 0.9, "[]", "[]", "openfda_510k") for i in range(n)]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return path


def test_candidates_exclude_subjects_before_applying_limit(tmp_path):
    db = _ledger(tmp_path, 3)
    all3 = candidates(db, limit=10, since_days=90)
    assert len(all3) == 3
    excluded = {all3[0]["subject"]}
    rest = candidates(db, limit=2, since_days=90, exclude_subjects=excluded)
    assert len(rest) == 2
    assert excluded.isdisjoint({row["subject"] for row in rest})


def test_research_enqueue_limit_counts_new_subjects_not_already_queued(tmp_path, monkeypatch, capsys):
    db = _ledger(tmp_path, 3)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    research_queue.heartbeat(str(db), "node-1")
    first = candidates(db, limit=1, since_days=90)[0]
    queued = research_queue.enqueue(str(db), kind="device_research", subject=first["subject"], mode="live",
                                   dedupe_key=f"device_research|{first['subject']}|live")
    assert queued.ok and queued.reason == "queued", queued

    args = type("Args", (), {"data_dir": None, "limit": 2, "days": 90, "node": "node-1",
                             "subject": None, "json": True})()
    assert cli.cmd_research_enqueue(args) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["queued"] == 2, result
    assert result["already_queued"] == 0, result
    stored = research_queue.task_subjects(str(db))
    assert stored == {row["subject"] for row in candidates(db, limit=10, since_days=90)}
