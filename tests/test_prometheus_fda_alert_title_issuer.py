"""PROMETHEUS Round 60: FDA device-alert titles can supply a heuristic issuer for related matching."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import PRESENT, _fda_alert_title_issuer, event_research


def test_fda_alert_title_issuer_extracts_company_before_verb():
    assert _fda_alert_title_issuer("美国 FDA · 早期警示 · Early Alert: Edwards Lifesciences Removes ECLIPTIS System") == "Edwards Lifesciences"
    assert _fda_alert_title_issuer("美国 FDA · 召回确认通告 · Electric Bed Recall: Medline Removes or Corrects Beds") == "Medline"
    assert _fda_alert_title_issuer("美国 FDA · 召回确认通告 · Balloon Pump Correction: Datascope/Getinge Updates Use Instructions") == "Datascope/Getinge"
    assert _fda_alert_title_issuer("普通标题") == ""


def test_fda_alert_event_uses_heuristic_issuer_for_related_regulatory(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_alert", "safety_event", "美国 FDA · 早期警示 · Early Alert: Edwards Lifesciences Removes ECLIPTIS System", "", "announced",
                 "2026-12-12", "2026-12-12", "2026-12-12T00:00:00+00:00", 0.7, 0.8, "fda_device_alerts",
                 json.dumps([{"name": "美国 FDA", "role": "regulator"}, {"name": "fda_device_alerts:1", "role": "notice"}]),
                 "[]", json.dumps({"issuer": "", "product": "Early Alert: Edwards Lifesciences Removes ECLIPTIS System"}), "2026-12-12"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_reg", "regulatory_approval", "Edwards Lifesciences 获 PMA 批准 P1", "", "announced",
                 "2026-12-01", "2026-12-01", "2026-12-01T00:00:00+00:00", 0.7, 0.8, "openfda_pma",
                 json.dumps([{"name": "Edwards Lifesciences", "role": "manufacturer"}]), "[]", "{}", "2026-12-01"))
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
    record = event_research(radar, reference, "ev_alert")
    by_id = {section.section_id: section for section in record.sections}
    entity_text = " ".join(by_id["entities"].facts)
    assert "厂商（标题解析，启发式）：Edwards Lifesciences" in entity_text
    assert "厂商来自标题解析（启发式）" in entity_text
    assert by_id["related_regulatory"].status == PRESENT
    assert "Edwards Lifesciences" in " ".join(by_id["related_regulatory"].facts)


def test_fda_alert_joint_issuers_split_for_matching(tmp_path):
    assert _fda_alert_title_issuer("美国 FDA · 召回确认通告 · Balloon Pump Correction: Datascope/Getinge Updates Use") == "Datascope/Getinge"
    assert _fda_alert_title_issuer("美国 FDA · 召回确认通告 · Positive Airway Pressure Device Correction: BMC Medical and React Health Update Firmware") == "BMC Medical and React Health"
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_alert", "safety_event", "美国 FDA · 召回确认通告 · Positive Airway Pressure Device Correction: BMC Medical and React Health Update Firmware", "", "announced",
                 "2026-12-12", "2026-12-12", "2026-12-12T00:00:00+00:00", 0.7, 0.8, "fda_device_alerts",
                 json.dumps([{"name": "美国 FDA", "role": "regulator"}]), "[]", json.dumps({"issuer": "", "product": "x"}), "2026-12-12"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_saf", "safety_event", "React Health 召回 CPAP 设备", "", "announced",
                 "2026-12-01", "2026-12-01", "2026-12-01T00:00:00+00:00", 0.7, 0.8, "openfda_recall",
                 json.dumps([{"name": "React Health", "role": "manufacturer"}]), "[]", "{}", "2026-12-01"))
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
    record = event_research(radar, reference, "ev_alert")
    safety = {s.section_id: s for s in record.sections}["related_safety"]
    assert safety.status == PRESENT
    assert "React Health" in " ".join(safety.facts)
