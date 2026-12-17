"""PROMETHEUS Round 23: event research keeps the event source URL and /research detail links it."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import event_research, save_report
from medradar.radar.research_pages import _safe_source_url, detail_body

SAFETY = "ev_89abcdef0123456789abcdef"


def _fixtures(tmp_path, url="https://www.sec.gov/Archives/example.htm"):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (SAFETY, "safety_event", "Acme Medical recall of Device X", "", "announced",
                 "2026-12-08", "2026-12-08", "2026-12-08T10:00:00+00:00", 0.6, 0.8, "openfda_recall",
                 json.dumps([{"name": "Acme Medical", "role": "recalling_firm"}]),
                 json.dumps([{"url": url, "source_type": "sec_8k"}]), "{}", "2026-12-08T10:00:00+00:00"))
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


def test_event_evidence_keeps_source_url_and_detail_renders_link(tmp_path):
    radar, reference = _fixtures(tmp_path)
    record = event_research(radar, reference, SAFETY)
    event_section = {s.section_id: s for s in record.sections}["event"]
    assert event_section.evidence[0].get("source_url") == "https://www.sec.gov/Archives/example.htm"
    save_report(radar, record, task_id="t1", kind="event")
    html = detail_body(radar, SAFETY)
    assert html is not None
    assert '<a href="https://www.sec.gov/Archives/example.htm" rel="noopener">原文链接</a>' in html


def test_unsafe_source_urls_are_not_kept_or_linked(tmp_path):
    radar, reference = _fixtures(tmp_path, url="javascript:alert(1)")
    record = event_research(radar, reference, SAFETY)
    event_section = {s.section_id: s for s in record.sections}["event"]
    assert "source_url" not in event_section.evidence[0]
    assert _safe_source_url("javascript:alert(1)") == ""
    assert _safe_source_url("https://user:pass@example.com/x") == ""
    assert _safe_source_url("https://www.sec.gov/example") == "https://www.sec.gov/example"
