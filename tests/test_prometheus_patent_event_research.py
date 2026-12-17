"""PROMETHEUS Round 46: high-confidence patent registry events enter strategic event research."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_tasks import candidates

from medradar.radar.research import STRATEGIC_EVENT_KINDS
from medradar.radar.research_pages import EVENT_TYPE_LABELS
from medradar.radar.research_tasks import is_medtech_strategic_event


def test_patent_gate_accepts_registry_high_importance_and_rejects_noise():
    assert "patent" in STRATEGIC_EVENT_KINDS
    good = {"event_type": "patent", "source_id": "uspto_patents", "importance": 0.6,
            "extra_json": json.dumps({"industry_match": "registry", "patent_id": "US20250017598A1"})}
    assert is_medtech_strategic_event(good) is True
    weak = {"event_type": "patent", "source_id": "uspto_patents", "importance": 0.15,
            "extra_json": json.dumps({"industry_match": "unverified"})}
    assert is_medtech_strategic_event(weak) is False
    assert is_medtech_strategic_event({"event_type": "patent", "source_id": "uspto_patents"}) is False


def test_patent_candidate_uses_first_detected_window(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_pat", "patent", "Medtronic 获得专利授权 US20250017598A1", "", "announced",
                 "2021-10-12", "2021-10-12", "2026-12-10T00:00:00+00:00", 0.6, 0.8, "uspto_patents",
                 json.dumps([{"name": "Medtronic", "role": "assignee"}]), "[]",
                 json.dumps({"industry_match": "registry", "patent_id": "US20250017598A1"}), "2026-12-10"))
    con.commit()
    con.close()
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    assert [r["subject"] for r in rows] == ["ev_pat"]
    assert rows[0]["kind"] == "event_research"


def test_patent_event_type_has_chinese_label():
    assert EVENT_TYPE_LABELS["patent"] == "专利授权"
