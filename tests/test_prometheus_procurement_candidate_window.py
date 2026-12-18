"""PROMETHEUS Round 63: historical procurement awards discovered recently enter event research via discovery date."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_tasks import candidates


def _db(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_proc", "procurement_award", "PHILIPS NORTH AMERICA LLC 获得 Department of Veterans Affairs 的采购合同 $548,807", "", "announced",
                 "2022-05-01", "2022-05-01", "2026-12-17T16:14:47+00:00", 0.5, 0.8, "usaspending_procurement",
                 json.dumps([{"name": "PHILIPS NORTH AMERICA LLC", "role": "supplier"}]), "[]",
                 json.dumps({"contract_value": 548807.35, "company_key": "philips"}), "2026-12-17"))
    con.commit()
    con.close()
    return db


def test_recently_discovered_historical_procurement_is_a_candidate(tmp_path):
    db = _db(tmp_path)
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    assert [(r["subject"], r["kind"]) for r in rows] == [("ev_proc", "event_research")]
