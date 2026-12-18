"""PROMETHEUS Round 53: regulator-only event entities add issuer/product context from extra_json."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import UNKNOWN, event_research


def _fixture(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_alert", "safety_event", "英国 MHRA · 现场安全通告 · Acme Device · Pump X", "", "announced",
                 "2026-12-12", "2026-12-12", "2026-12-12T00:00:00+00:00", 0.7, 0.8, "mhra_fsn",
                 json.dumps([{"name": "英国 MHRA", "role": "regulator"}, {"name": "mhra_fsn:1", "role": "notice"}]),
                 "[]", json.dumps({"issuer": "Acme Device", "product": "Pump X", "notice_id": "1"}),
                 "2026-12-12"))
    con.commit()
    con.close()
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
    ref.commit()
    ref.close()
    return radar, reference


def test_entities_section_adds_issuer_product_for_regulator_only_event(tmp_path):
    radar, reference = _fixture(tmp_path)
    record = event_research(radar, reference, "ev_alert")
    entities = {s.section_id: s for s in record.sections}["entities"]
    facts = " ".join(entities.facts)
    assert "补充（来自事件 extra_json，非实体表）" in facts
    assert "厂商：Acme Device" in facts and "产品：Pump X" in facts


def test_regulator_only_without_issuer_explains_unknown_boundary(tmp_path):
    radar, reference = _fixture(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("UPDATE intel_event SET event_id = ?, title = ?, extra_json = ? WHERE event_id = ?",
                ("ev_bare", "MHRA：Field Safety Notices: 2 to 6 November 2026", json.dumps({"notice_id": "2"}), "ev_alert"))
    con.commit()
    con.close()
    record = event_research(radar, reference, "ev_bare")
    related = {s.section_id: s for s in record.sections}["related_regulatory"]
    assert related.status == UNKNOWN
    assert "通告信息边界" in related.gap and "没有可用的厂商或公司实体名" in related.gap
