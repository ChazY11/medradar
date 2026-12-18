"""PROMETHEUS Round 33: research quality report exposes the /research summary as JSON."""
from __future__ import annotations

import json
import sqlite3

from tools.ops.research_quality_report import build_report, diff_reports


def test_build_report_splits_all_device_event(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT)")
    con.execute("INSERT INTO intel_event VALUES ('ev_1', 'regulatory_approval')")
    con.execute("CREATE TABLE research_report (report_id TEXT, task_id TEXT, kind TEXT, subject TEXT, title TEXT,"
                " generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    device = [{"id": "identity", "title": "身份", "status": "present"},
              {"id": "patents", "title": "专利", "status": "absent"}]
    event = [{"id": "event", "title": "事件事实", "status": "present"},
             {"id": "entities", "title": "涉及实体", "status": "present"}]
    con.executemany("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)", [
        ("r1", None, "device", "K1", "d", "2026-12-17T00:00:00+00:00", json.dumps(device), 2, 1, 1),
        ("r2", None, "event", "ev_1", "e", "2026-12-17T00:00:00+00:00", json.dumps(event), 3, 0, 1),
    ])
    con.commit()
    con.close()
    report = build_report(str(db))
    assert report["all"]["records"] == 2
    assert report["device"]["records"] == 1 and report["event"]["records"] == 1
    device_sections = {s["id"]: s for s in report["device"]["sections"]}
    assert device_sections["identity"]["present"] == 1
    assert device_sections["patents"]["absent"] == 1
    assert report["event_types"] == {"regulatory_approval": 1}


def test_diff_reports_handles_simplified_baseline_and_sections():
    current = {
        "all": {"records": 5, "facts_total": 50, "gaps_total": 20, "evidence_total": 30,
                "sections": [{"id": "identity", "present": 4, "absent": 1, "unknown": 0}]},
        "event_types": {"safety_event": 3, "procurement_award": 2},
    }
    baseline = {
        "all": {"records": 4, "facts": 40, "gaps": 18, "evidence": 28,
                "sections": [{"id": "identity", "present": 3, "absent": 1, "unknown": 0}]},
        "event_types": {"safety_event": 2},
    }
    diff = diff_reports(current, baseline)
    assert diff["summary"]["all"]["records_delta"] == 1
    assert diff["summary"]["all"]["facts_total_delta"] == 10
    assert diff["summary"]["all"]["evidence_total_delta"] == 2
    assert diff["sections"]["all"]["identity"]["present_delta"] == 1
    assert diff["event_types"] == {"procurement_award": 2, "safety_event": 1}


def test_diff_reports_skips_sections_when_baseline_lacks_them():
    current = {"all": {"records": 2, "facts_total": 2, "gaps_total": 0, "evidence_total": 0,
                         "sections": [{"id": "identity", "present": 2, "absent": 0, "unknown": 0}]}}
    baseline = {"all": {"records": 1, "facts": 1, "gaps": 0, "evidence": 0}}
    diff = diff_reports(current, baseline)
    assert diff["sections"] == {}
    assert diff["summary"]["all"]["records_delta"] == 1
