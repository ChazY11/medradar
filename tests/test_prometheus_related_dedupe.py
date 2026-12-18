"""PROMETHEUS Round 55: related event matches deduplicate same event across name variants."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import PRESENT, event_research


def test_related_events_dedupe_across_name_variants(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_src", "safety_event", "Abbott Medical (CRM-Sylmar) MDR 1（Malfunction）", "", "announced",
                 "2026-12-10", "2026-12-10", "2026-12-10T00:00:00+00:00", 0.6, 0.8, "openfda_maude",
                 json.dumps([{"name": "Abbott Medical (CRM-Sylmar)", "role": "manufacturer"}]), "[]", "{}", "2026-12-10"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_reg", "regulatory_approval", "Abbott Medical 获 PMA 批准 P123", "", "announced",
                 "2026-12-01", "2026-12-01", "2026-12-01T00:00:00+00:00", 0.7, 0.8, "openfda_pma",
                 json.dumps([{"name": "Abbott Medical", "role": "manufacturer"}]), "[]", "{}", "2026-12-01"))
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
    record = event_research(radar, reference, "ev_src")
    related = {s.section_id: s for s in record.sections}["related_regulatory"]
    assert related.status == PRESENT
    assert "1 条监管审批事件" in " ".join(related.facts)
    assert related.evidence[0]["rows"] == 1


def test_related_hits_globally_newest_first(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    for eid, et, title, date, ents in [
        ("ev_src", "safety_event", "Alpha Medical recall", "2026-12-10", [{"name": "Alpha Medical", "role": "manufacturer"}, {"name": "Beta Medical", "role": "manufacturer"}]),
        ("ev_a", "regulatory_approval", "Alpha Medical 获 PMA 批准 P1", "2026-12-01", []),
        ("ev_b", "regulatory_approval", "Beta Medical 获 PMA 批准 P2", "2026-12-10", []),
    ]:
        con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (eid, et, title, "", "announced", date, date, date + "T00:00:00+00:00", 0.6, 0.8, "src",
                     json.dumps(ents), "[]", "{}", date))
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
    record = event_research(radar, reference, "ev_src")
    related = {s.section_id: s for s in record.sections}["related_regulatory"]
    assert "按名称「Alpha Medical、Beta Medical」匹配到 2 条" in related.facts[0]
    assert related.facts[1].startswith("2026-12-10") and related.facts[2].startswith("2026-12-01")
