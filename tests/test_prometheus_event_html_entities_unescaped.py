"""PROMETHEUS Round 81: event_research unescapes HTML entities in title and summary."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import event_research


def test_event_title_and_summary_html_entities_unescaped(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_html", "safety_event", "Abbott&rsquo;s device update", "Boston Scientific&rsquo;s   launch &amp; more", "announced",
                 "2026-12-12", "2026-12-12", "2026-12-12T00:00:00+00:00", 0.7, 0.8, "news_mdo",
                 json.dumps([{"name": "Abbott", "role": "manufacturer"}]), "[]", "{}", "2026-12-12"))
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
    record = event_research(radar, ref, "ev_html")
    facts = {s.section_id: s for s in record.sections}["event"].facts
    assert record.title == "Abbott’s device update"
    assert "Abbott’s device update" in facts[0]
    assert "Boston Scientific’s launch & more" in facts[1]
    assert "&rsquo;" not in " ".join(facts) and "&amp;" not in " ".join(facts)
