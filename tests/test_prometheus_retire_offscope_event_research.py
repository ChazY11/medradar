"""PROMETHEUS Round 8: retiring off-scope event research reports is dry-run by default and backed up."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "retire_offscope", ROOT / "tools" / "ops" / "retire_offscope_event_research.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _db(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE intel_event(event_id TEXT, event_type TEXT, title TEXT, summary TEXT, source_id TEXT);
      CREATE TABLE research_report(report_id TEXT, task_id TEXT, kind TEXT, subject TEXT, title TEXT,
        generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER);
      CREATE TABLE research_task(task_id TEXT, dedupe_key TEXT, kind TEXT, subject TEXT, label TEXT, state TEXT);
    """)
    con.execute("INSERT INTO intel_event VALUES(?,?,?,?,?)",
                ("ev_noise", "licensing", "Ford reaches American Red Cross Mission Leader status", "", "news_prnews_health"))
    con.execute("INSERT INTO intel_event VALUES(?,?,?,?,?)",
                ("ev_keep", "product_launch", "Medtronic launches a catheter", "510(k) clearance", "news_prnews_health"))
    con.execute("INSERT INTO research_report VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("r1", "t1", "event", "ev_noise", "noise", "2026-12-17", "[]", 0, 1, 0))
    con.execute("INSERT INTO research_report VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("r2", "t2", "event", "ev_keep", "keep", "2026-12-17", "[]", 1, 0, 0))
    con.execute("INSERT INTO research_report VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("r3", "t3", "device", "K260821", "device", "2026-12-17", "[]", 1, 0, 1))
    con.execute("INSERT INTO research_task VALUES(?,?,?,?,?,?)", ("t1", "event_research|ev_noise|live", "event_research", "ev_noise", "noise", "DONE"))
    con.execute("INSERT INTO research_task VALUES(?,?,?,?,?,?)", ("t2", "event_research|ev_keep|live", "event_research", "ev_keep", "keep", "DONE"))
    con.execute("INSERT INTO research_task VALUES(?,?,?,?,?,?)", ("t3", "device_research|K260821|live", "device_research", "K260821", "device", "DONE"))
    con.commit()
    con.close()
    return path


def test_dry_run_lists_offscope_and_changes_nothing(tmp_path):
    tool = _load_tool()
    db = _db(tmp_path)
    result = tool.retire(str(db), str(tmp_path / "backups"))
    assert result["offscope"] == 1 and result["kept"] == 1
    assert result["applied"] is False and result["reports_deleted"] == 0
    con = sqlite3.connect(db)
    assert con.execute("SELECT count(*) FROM research_report").fetchone()[0] == 3
    con.close()


def test_apply_backs_up_then_deletes_only_offscope_event_rows(tmp_path):
    tool = _load_tool()
    db = _db(tmp_path)
    backups = tmp_path / "backups"
    result = tool.retire(str(db), str(backups), apply=True)
    assert result["applied"] is True and result["reports_deleted"] == 1 and result["tasks_deleted"] == 1
    backup = Path(result["backup"])
    assert backup.is_file()
    lines = [json.loads(line) for line in backup.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert {row["table"] for row in lines} == {"research_report", "research_task"}
    assert all(row["subject"] == "ev_noise" for row in lines)
    con = sqlite3.connect(db)
    reports = dict(con.execute("SELECT subject, kind FROM research_report").fetchall())
    tasks = {r[0] for r in con.execute("SELECT subject FROM research_task").fetchall()}
    con.close()
    assert reports == {"ev_keep": "event", "K260821": "device"}
    assert tasks == {"ev_keep", "K260821"}
