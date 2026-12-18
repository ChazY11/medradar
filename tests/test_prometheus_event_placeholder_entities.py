"""PROMETHEUS Round 76: placeholder acquisition entities are filtered from event research."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import _looks_like_placeholder_entity, event_research


def test_placeholder_entity_rules():
    for junk in ("by the Company", "pursuant", "all", "technology", "the assets",
                 "certain assets", "from Life Molecular Imaging", "inventory was fully amortized",
                 "Intangible Assets The Company records goodwill when consideration paid",
                 "entities since the acquisition date", "the issued share capital", "the IRRA flow product"):
        assert _looks_like_placeholder_entity(junk), junk
    for good in ("Lantheus", "Cerveau", "icometrix NV", "Boston Scientific", "Johnson & Johnson",
                 "The University Of Liverpool", "The Binding Site Group , Ltd.",
                 "The Belport Company Inc., DBA Gingi-Pak"):
        assert not _looks_like_placeholder_entity(good), good


def test_event_research_filters_placeholder_entities(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_acq", "acquisition", "Lantheus 收购 Cerveau", "", "announced",
                 "2023-02-06", "2023-02-06", "2026-12-18T00:00:00+00:00", 0.75, 0.8, "sec_edgar",
                 json.dumps([{"name": "Lantheus", "role": "acquirer"}, {"name": "Cerveau", "role": "target"},
                             {"name": "by the Company", "role": "target"}, {"name": "pursuant", "role": "acquirer"}]),
                 "[]", "{}", "2026-12-18"))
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
    entities = {s.section_id: s for s in record.sections}["entities"]
    text = " ".join(entities.facts)
    assert "Lantheus（acquirer）" in text and "Cerveau（target）" in text
    assert "by the Company" not in text and "pursuant" not in text
