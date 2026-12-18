"""PROMETHEUS Round 46: high-confidence patent registry events enter strategic event research."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_tasks import candidates

from medradar.radar.research import PRESENT, STRATEGIC_EVENT_KINDS, event_research
from medradar.radar.research_pages import EVENT_TYPE_LABELS
from medradar.radar.research_tasks import is_medtech_strategic_event


def test_patent_gate_accepts_registry_high_importance_and_rejects_noise():
    assert "patent" in STRATEGIC_EVENT_KINDS
    good = {"event_type": "patent", "source_id": "uspto_patents", "importance": 0.6,
            "extra_json": json.dumps({"industry_match": "registry", "patent_id": "US20250017598A1"})}
    assert is_medtech_strategic_event(good) is True
    weak = {"event_type": "patent", "source_id": "uspto_patents", "importance": 0.15,
            "extra_json": json.dumps({"industry_match": "unverified"})}
    assert is_medtech_strategic_event(weak) is False
    assert is_medtech_strategic_event({"event_type": "patent", "source_id": "uspto_patents"}) is False


def test_patent_candidate_uses_first_detected_window(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_pat", "patent", "Medtronic 获得专利授权 US20250017598A1", "", "announced",
                 "2021-10-12", "2021-10-12", "2026-12-10T00:00:00+00:00", 0.6, 0.8, "uspto_patents",
                 json.dumps([{"name": "Medtronic", "role": "assignee"}]), "[]",
                 json.dumps({"industry_match": "registry", "patent_id": "US20250017598A1"}), "2026-12-10"))
    con.commit()
    con.close()
    rows = candidates(db, limit=20, since_days=90, include_strategic=True)
    assert [r["subject"] for r in rows] == ["ev_pat"]
    assert rows[0]["kind"] == "event_research"


def test_patent_event_type_has_chinese_label():
    assert EVENT_TYPE_LABELS["patent"] == "专利授权"


def test_patent_event_uses_owner_for_patents_section(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_pat", "patent", "Medtronic Vascular Galway 获得专利授权 US11141572B2", "", "announced",
                 "2021-10-12", "2021-10-12", "2026-12-10T00:00:00+00:00", 0.6, 0.8, "uspto_patents",
                 json.dumps([{"name": "US11141572B2", "role": "patent"},
                             {"name": "Medtronic Vascular Galway", "role": "owner"}]), "[]",
                 json.dumps({"industry_match": "registry", "patent_id": "US11141572B2"}), "2026-12-10"))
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
    ref.execute("INSERT INTO bulk_patent_assignee VALUES (?,?,?)",
                ("US11141572B2", "Medtronic Vascular Galway", "MEDTRONIC VASCULAR GALWAY"))
    ref.commit()
    ref.close()
    record = event_research(radar, reference, "ev_pat")
    patents = {s.section_id: s for s in record.sections}["patents"]
    assert patents.status == PRESENT
    assert "Medtronic" in " ".join(patents.facts) or "专利" in " ".join(patents.facts)


def test_related_evidence_key_uses_matched_owner_not_patent_id(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_pat", "patent", "Biosense Webster (Israel) Ltd. 获得专利授权 US12576243B2", "", "announced",
                 "2021-10-12", "2021-10-12", "2026-12-10T00:00:00+00:00", 0.6, 0.8, "uspto_patents",
                 json.dumps([{"name": "US12576243B2", "role": "patent"},
                             {"name": "Biosense Webster", "role": "owner"}]), "[]",
                 json.dumps({"industry_match": "registry", "patent_id": "US12576243B2"}), "2026-12-10"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_reg", "regulatory_approval", "Biosense Webster, Inc. 获 PMA 批准 P040036/S102", "", "announced",
                 "2026-12-05", "2026-12-05", "2026-12-05T00:00:00+00:00", 0.7, 0.8, "openfda_pma",
                 json.dumps([{"name": "Biosense Webster, Inc.", "role": "manufacturer"}]), "[]", "{}", "2026-12-05"))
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
    record = event_research(radar, reference, "ev_pat")
    related = {s.section_id: s for s in record.sections}["related_regulatory"]
    assert related.status == PRESENT
    assert related.evidence[0]["key"] == "Biosense Webster"
    assert "Biosense Webster" in " ".join(related.facts)
