"""PROMETHEUS Round 14: research quality summary (section coverage + average facts/evidence) on /research."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_pages import index_body, quality_summary


def _db(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE research_report (report_id TEXT PRIMARY KEY, task_id TEXT, kind TEXT, subject TEXT,"
                " title TEXT, generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    device = [{"id": "identity", "title": "身份", "status": "present"},
              {"id": "failures", "title": "失效与召回", "status": "unknown"}]
    event = [{"id": "event", "title": "事件事实", "status": "present"},
             {"id": "entities", "title": "涉及实体", "status": "absent"}]
    old = [{"id": "identity", "title": "身份", "status": "unknown"}]
    rows = [
        ("r1", None, "device", "K1", "device", "2026-12-17T01:00:00+00:00", json.dumps(device), 2, 1, 3),
        ("r0", None, "device", "K1", "device", "2026-12-16T01:00:00+00:00", json.dumps(old), 9, 9, 9),
        ("r2", None, "event", "ev_1", "event", "2026-12-17T02:00:00+00:00", json.dumps(event), 4, 2, 1),
    ]
    con.executemany("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return path


def test_quality_summary_counts_latest_records_by_section(tmp_path):
    db = _db(tmp_path)
    all_summary = quality_summary(db)
    assert all_summary["records"] == 2
    assert all_summary["facts_total"] == 6 and all_summary["evidence_total"] == 4
    by_id = {s["id"]: s for s in all_summary["sections"]}
    assert by_id["identity"]["present"] == 1 and by_id["identity"]["title"] == "身份"
    assert by_id["failures"]["unknown"] == 1
    event_summary = quality_summary(db, kind="event")
    assert event_summary["records"] == 1
    assert [s["id"] for s in event_summary["sections"]] == ["event", "entities"]
    assert event_summary["sections"][1]["absent"] == 1
    assert quality_summary(db, kind="device")["records"] == 1


def test_index_body_prints_quality_summary(tmp_path):
    db = _db(tmp_path)
    html = index_body(db)
    assert "各节有证据比例" in html
    assert "设备研究 各节有证据比例（1 份）" in html
    assert "平均每份事实 2.0" in html
    assert "事件研究 各节有证据比例（1 份）" in html
    assert "平均每份事实 4.0" in html
    assert "事件事实" in html and "身份" in html
    event_html = index_body(db, kind="event")
    assert "各节有证据比例（1 份）" in event_html
