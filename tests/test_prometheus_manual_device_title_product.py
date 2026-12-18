"""PROMETHEUS Round 72: manual device research titles include ledger-resolved product names."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import research_subject


def test_manual_title_keeps_label_and_adds_resolved_device_name(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_510", "regulatory_approval", "Shenzhen Jermei 获 510(k) 清关 K261104：Portable Mesh Nebulizer", "", "announced",
                 "2026-11-19", "2026-11-19", "2026-11-19T00:00:00+00:00", 0.7, 0.8, "openfda_510k",
                 json.dumps([{"name": "Shenzhen Jermei Medical Device Technology Co., Ltd.", "role": "manufacturer"}]),
                 "[]", json.dumps({"device_name": "Portable Mesh Nebulizer (JM802)"}), "2026-11-19"))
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
    record = research_subject(radar, ref, "K261104", title="K261104（人工重排）")
    assert record.title == "K261104：Portable Mesh Nebulizer (JM802)（人工重排）"
    normal = research_subject(radar, ref, "K261104", title="Custom title")
    assert normal.title == "Custom title"
    default_title = research_subject(radar, ref, "K261104", title="")
    assert default_title.title == "K261104：Portable Mesh Nebulizer (JM802)"
    legacy_default = research_subject(radar, ref, "K261104", title="K261104 研究记录")
    assert legacy_default.title == "K261104：Portable Mesh Nebulizer (JM802)"
