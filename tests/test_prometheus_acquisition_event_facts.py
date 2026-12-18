"""PROMETHEUS Round 75: acquisition event research surfaces ownership and status_history facts."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import event_research


def test_acquisition_event_facts_include_ownership_and_status_history(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_acq", "acquisition", "Lantheus 收购 Cerveau", "", "announced",
                 "2023-02-06", "2023-02-06", "2026-12-18T00:00:00+00:00", 0.75, 0.8, "sec_edgar",
                 json.dumps([{"name": "Lantheus", "role": "acquirer"}, {"name": "Cerveau", "role": "target"}]),
                 "[]", json.dumps({"ownership_percent": 100, "stake_purchase": True,
                                   "status_history": [{"event_date": "2023-01-01", "status": "announced"},
                                                      {"event_date": "2023-02-06", "status": "completed"}]}), "2026-12-18"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_reg", "regulatory_approval", "Lantheus 获 PMA 批准 P123", "", "announced",
                 "2026-01-01", "2026-01-01", "2026-01-01T00:00:00+00:00", 0.7, 0.8, "openfda_pma",
                 json.dumps([{"name": "Lantheus", "role": "manufacturer"}]), "[]", "{}", "2026-01-01"))
    con.commit(); con.close()
    ref = tmp_path / "reference.db"
    c = sqlite3.connect(ref)
    c.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
    """)
    c.commit(); c.close()
    record = event_research(radar, ref, "ev_acq")
    facts = {s.section_id: s for s in record.sections}["event"].facts
    text = " ".join(facts)
    assert "台账首次发现：2026-12-18（事件日期 2023-02-06；事件日期早于发现日期，属历史/补录事件）" in text
    assert "ownership_percent=100" in text and "stake_purchase=True" in text
    assert "交易状态序列（extra_json.status_history）：announced（2023-01-01） → completed（2023-02-06）" in text
    related = {s.section_id: s for s in record.sections}["related_regulatory"]
    assert "公司级背景，不表示与本次交易直接相关" in " ".join(related.facts)
