"""PROMETHEUS Round 86: related facts add company-level background caveat by event type."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import event_research


def test_patent_and_product_launch_related_facts_have_context_caveat(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_pat", "patent", "Acme Medical 获得专利授权 US123", "", "announced",
                 "2026-12-01", "2026-12-01", "2026-12-01T00:00:00+00:00", 0.6, 0.8, "uspto_patents",
                 json.dumps([{"name": "Acme Medical", "role": "owner"}]), "[]", "{}", "2026-12-01"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_pl", "product_launch", "Acme Medical launches new stent", "", "announced",
                 "2026-12-01", "2026-12-01", "2026-12-01T00:00:00+00:00", 0.6, 0.8, "news_mdo",
                 json.dumps([{"name": "Acme Medical", "role": "subject"}]), "[]", "{}", "2026-12-01"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_ap", "regulatory_approval", "Acme Medical 获 PMA 批准 P1", "", "announced",
                 "2026-11-01", "2026-11-01", "2026-11-01T00:00:00+00:00", 0.7, 0.8, "openfda_pma",
                 json.dumps([{"name": "Acme Medical", "role": "manufacturer"}]), "[]", "{}", "2026-11-01"))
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
    patent = {s.section_id: s for s in event_research(radar, ref, "ev_pat").sections}["related_regulatory"]
    assert "公司级背景，不表示与本次专利直接相关" in " ".join(patent.facts)
    launch = {s.section_id: s for s in event_research(radar, ref, "ev_pl").sections}["related_regulatory"]
    assert "公司级背景，不表示与本次产品发布直接相关" in " ".join(launch.facts)
    assert all("公司级背景" in f for f in patent.facts[:1] + launch.facts[:1])
