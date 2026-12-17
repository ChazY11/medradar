"""PROMETHEUS Round 21: related event facts carry the event id and /research detail links it to /intel/<id>."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import event_research, save_report
from medradar.radar.research_pages import detail_body

APPROVAL = "ev_0123456789abcdef01234567"
SAFETY = "ev_89abcdef0123456789abcdef"


def _fixtures(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    rows = [
        (APPROVAL, "regulatory_approval", "Acme Medical 获 510(k) 清关 K260821：Device X", "", "completed",
         "2026-12-05", "2026-12-05", "2026-12-14T10:00:00+00:00", 0.55, 0.9, "openfda_510k",
         json.dumps([{"name": "Acme Medical", "role": "manufacturer"}]), "[]",
         json.dumps({"k_number": "K260821"}), "2026-12-14T10:00:00+00:00"),
        (SAFETY, "safety_event", "Acme Medical recall of Device X", "", "announced",
         "2026-12-08", "2026-12-08", "2026-12-08T10:00:00+00:00", 0.6, 0.8, "openfda_recall",
         json.dumps([{"name": "Acme Medical", "role": "recalling_firm"}]), "[]", "{}",
         "2026-12-08T10:00:00+00:00"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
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


def test_related_event_facts_include_event_id_and_detail_links_it(tmp_path):
    radar, reference = _fixtures(tmp_path)
    record = event_research(radar, reference, SAFETY)
    related = {s.section_id: s for s in record.sections}["related_regulatory"]
    assert APPROVAL in " ".join(related.facts)
    save_report(radar, record, task_id="t1", kind="event")
    html = detail_body(radar, SAFETY)
    assert html is not None
    assert f'<a href="/intel/{APPROVAL}">{APPROVAL}</a>' in html
