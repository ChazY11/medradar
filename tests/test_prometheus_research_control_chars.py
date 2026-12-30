"""PROMETHEUS Round 91: research text strips ASCII control chars and fixes corrupted FDA label."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import PRESENT, _clean_control, _section, event_research, research_subject


def test_clean_control_and_section():
    assert _clean_control("A\x0eB\x1fC") == "ABC"
    assert _clean_control("PulseSelect\x99 X\u0378 Y\u200bZ") == "PulseSelect™ X YZ"
    sec = _section("x", "T", PRESENT, facts=["bad\x0eproduct"], gap="gap\x0c")
    assert sec.facts == ["badproduct"] and sec.gap == "gap"


def test_research_subject_title_and_ledger_identity_clean(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT,"
                " event_date TEXT, source_published_at TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " source_id TEXT, entities_json TEXT, evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_1", "regulatory_approval", "Acme 获 510(k) K999999：Bad\x0eProduct", "", "announced",
                 "2026-12-01", "2026-12-01", "2026-12-01T00:00:00+00:00", 0.7, 0.8, "openfda_510k",
                 json.dumps([{"name": "Acme", "role": "manufacturer"}]), "[]",
                 json.dumps({"device_name": "Bad\x0eProduct"}), "2026-12-01"))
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
    record = research_subject(radar, ref, "K999999", title="")
    assert record.title == "K999999：BadProduct"
    by_id = {s.section_id: s for s in record.sections}
    assert "身份取自事件台账的 FDA 记录" in " ".join(by_id["identity"].facts)
    assert "\ufffd" not in " ".join(by_id["identity"].facts)
    assert "\x0e" not in " ".join(by_id["identity"].facts)


def test_event_research_title_collapses_multiline_recall_layout_whitespace(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute(
        "CREATE TABLE intel_event(event_id TEXT,event_type TEXT,status TEXT,title TEXT,summary TEXT,"
        "event_date TEXT,first_detected_at TEXT,source_id TEXT,importance REAL,entities_json TEXT,"
        "evidence_json TEXT,extra_json TEXT)"
    )
    title = "Boston Scientific 召回 Vercise DBS\r\nModel DB-7164\n  Neural Navigator"
    con.execute(
        "INSERT INTO intel_event VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
        ("ev_1", "safety_event", "active", title, "", "2026-12-01",
         "2026-12-01T00:00:00+00:00", "openfda_recall", 0.8, "[]", "[]", "{}"),
    )
    con.commit()
    con.close()
    ref = tmp_path / "reference.db"
    ref.touch()
    record = event_research(radar, ref, "ev_1", title=title)
    assert record.title == "Boston Scientific 召回 Vercise DBS Model DB-7164 Neural Navigator"
    assert "\n" not in record.title and "\r" not in record.title
