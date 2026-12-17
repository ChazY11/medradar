"""PROMETHEUS Round 31: event detail renders **bold** facts and CN announcement identifiers appear in event facts."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import event_research, save_report
from medradar.radar.research_pages import detail_body

REG = "ev_0123456789abcdef01234567"


def _fixtures(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (REG, "procurement_award", "PHILIPS NORTH AMERICA LLC 获得 VA 采购合同 $1,535,509",
                 "Award Amount 是**承诺额**，不是交付额，也不是营收。", "announced", "2026-12-12", "2026-12-12",
                 "2026-12-12T10:00:00+00:00", 0.7, 0.8, "usaspending_procurement",
                 json.dumps([{"name": "PHILIPS NORTH AMERICA LLC", "role": "supplier"}]),
                 json.dumps([{"url": "https://example.gov/award/1", "quote": "award"}]),
                 json.dumps({"contract_value": 1535508.74, "company_key": "philips",
                             "sec_code": "002086", "announcement_id": "1225596283"}),
                 "2026-12-12T10:00:00+00:00"))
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


def test_event_detail_emphasizes_markdown_bold_and_shows_cn_ids(tmp_path):
    radar, reference = _fixtures(tmp_path)
    record = event_research(radar, reference, REG)
    event_section = {s.section_id: s for s in record.sections}["event"]
    assert "sec_code=002086" in " ".join(event_section.facts)
    assert "announcement_id=1225596283" in " ".join(event_section.facts)
    save_report(radar, record, task_id="t1", kind="event")
    html = detail_body(radar, REG)
    assert html is not None
    assert "<strong>承诺额</strong>" in html
    assert "**承诺额**" not in html
