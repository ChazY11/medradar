"""PROMETHEUS Round 65: related match facts distinguish company_key matches from entity-name matches."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import PRESENT, event_research


def test_procurement_related_match_uses_company_key_wording(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_proc", "procurement_award", "PHILIPS NORTH AMERICA LLC 获得 VA 采购合同", "", "announced",
                 "2022-05-01", "2022-05-01", "2026-12-17T00:00:00+00:00", 0.5, 0.8, "usaspending_procurement",
                 json.dumps([{"name": "CONT_1", "role": "contract"}, {"name": "PHILIPS NORTH AMERICA LLC", "role": "supplier"}]),
                 "[]", json.dumps({"company_key": "philips", "contract_value": 1}), "2026-12-17"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_saf", "safety_event", "Philips Healthcare 召回 Incisive CT", "", "announced",
                 "2026-11-01", "2026-11-01", "2026-11-01T00:00:00+00:00", 0.7, 0.8, "openfda_recall",
                 json.dumps([{"name": "Philips Healthcare", "role": "manufacturer"}]), "[]", "{}", "2026-11-01"))
    con.commit(); con.close()
    reference = tmp_path / "reference.db"
    ref = sqlite3.connect(reference)
    ref.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
    """)
    ref.commit(); ref.close()
    record = event_research(radar, reference, "ev_proc")
    safety = {s.section_id: s for s in record.sections}["related_safety"]
    assert safety.status == PRESENT
    assert safety.facts[0].startswith("按公司关键词「philips」匹配到 1 条安全事件")
    assert "公司级历史信号，不表示与本次采购合同直接相关" in safety.facts[0]
