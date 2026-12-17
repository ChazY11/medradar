"""PROMETHEUS F-001: research identity falls back to the event ledger (2026-12-17).

Measured on production: 271 of 466 latest research records (58%) had identity=unknown.
reference_slim.db has no fda_510k table; a newly cleared 510(k) (e.g. K260821) exists in
radar.db intel_event (extra_json.device_name, entities_json manufacturer, title) but not in
pma_approval/product_name. These tests lock the fallback: identity present, provenance named,
and downstream papers/patents sections receive company/brand instead of "no company name".
"""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import ABSENT, PRESENT, research_subject


def _radar(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " event_date TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        "ev_510", "regulatory_approval",
        "Anrei Medical (Hangzhou) Co., Ltd. 获 510(k) 清关 K260821：IGNIS Coagulation Forceps", "",
        "2026-12-05", "2026-12-14T21:11:46+00:00", 0.5, 0.9, "openfda_510k",
        json.dumps([{"name": "Anrei Medical (Hangzhou) Co., Ltd.", "role": "manufacturer"}]),
        json.dumps([{"url": "https://api.fda.gov/device/510k.json?search=k_number:K260821",
                     "source_type": "openfda_510k", "quote": "k_number=K260821 decision_date=2026-12-05"}]),
        json.dumps({"k_number": "K260821", "window_days": 60, "device_name": "IGNIS Coagulation Forceps", "product_code": "KGE"}),
        "2026-12-14T21:11:46+00:00"))
    con.commit()
    con.close()
    return path


def _reference(tmp_path, *, with_row=False):
    path = tmp_path / "reference.db"
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
      CREATE TABLE maude_failure_index(product_code TEXT, model_norm TEXT, brand_norm TEXT, event_type TEXT, date_received TEXT);
    """)
    if with_row:
        con.execute("INSERT INTO product_name VALUES('K260821', 'REFERENCE OWN NAME', 'device_description', 'x', '2026-12-10')")
    con.commit()
    con.close()
    return path


def test_identity_falls_back_to_ledger_event_when_reference_store_has_no_row(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(tmp_path / "corpus"))
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    record = research_subject(radar, reference, "K260821")
    by_id = {s.section_id: s for s in record.sections}
    identity = by_id["identity"]
    assert identity.status == PRESENT
    joined = " ".join(identity.facts)
    assert "IGNIS Coagulation Forceps" in joined
    assert "Anrei Medical (Hangzhou) Co., Ltd." in joined
    assert "事件台账" in joined, "provenance must say the identity came from the ledger, not the reference store"
    assert "KGE" in joined, "product_code from the event must be shown in identity"
    assert identity.evidence and identity.evidence[0]["table"] == "intel_event"
    # downstream sections now receive company/brand from the fallback instead of "no company name"
    assert by_id["papers"].status == ABSENT, by_id["papers"].gap
    assert by_id["patents"].status == ABSENT, by_id["patents"].gap
    # product_code KGE enables the MAUDE lookup: 0 rows in the fixture -> ABSENT, not UNKNOWN
    assert by_id["failures"].status == ABSENT, by_id["failures"].gap
    assert "KGE" in by_id["failures"].gap


def test_reference_store_row_still_wins_over_ledger_fallback(tmp_path, monkeypatch):
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(tmp_path / "corpus"))
    radar = _radar(tmp_path)
    reference = _reference(tmp_path, with_row=True)
    record = research_subject(radar, reference, "K260821")
    identity = {s.section_id: s for s in record.sections}["identity"]
    assert identity.status == PRESENT
    assert "REFERENCE OWN NAME" in " ".join(identity.facts)
    assert identity.evidence[0]["table"] == "product_name"
    assert "事件台账" not in " ".join(identity.facts)
