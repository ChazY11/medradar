"""CUA-008 (2026-12-29): an event research record must not deny its own safety event."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import PRESENT, event_research, save_report
from medradar.radar.research_pages import detail_body


def _db(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " status TEXT, event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL,"
                " entities_json TEXT, evidence_json TEXT, extra_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
        "ev_eafbccc4d0e4f7f8364abbc4", "safety_event",
        "Mindray DS USA, Inc. 召回 BeneVision Central Monitoring System (CMS) / Distributed（Z-0739-2027）",
        "FDA 召回 · 原因：Software design", "completed", "2026-11-16", "2026-12-25T08:36:39+00:00",
        "openfda_recall", 0.7, json.dumps([{"name": "Mindray DS USA, Inc.", "role": "manufacturer"}]),
        json.dumps([{"url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=224189"}]),
        json.dumps({"recall_number": "Z-0739-2027", "root_cause": "Software design", "product_code": "MSX"})))
    con.commit(); con.close()
    ref = tmp_path / "reference.db"
    con = sqlite3.connect(ref)
    con.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
    """)
    con.commit(); con.close()
    return radar, ref


def test_recall_research_record_counts_itself_as_safety_evidence(tmp_path):
    radar, ref = _db(tmp_path)
    record = event_research(radar, ref, "ev_eafbccc4d0e4f7f8364abbc4")
    sections = {s.section_id: s for s in record.sections}
    safety = sections["related_safety"]
    facts = " ".join(safety.facts)
    assert safety.status == PRESENT
    assert safety.facts[0].startswith("本条事件本身即安全事件：")
    assert "Z-0739-2027" in safety.facts[0] and "ev_eafbccc4d0e4f7f8364abbc4" in safety.facts[0]
    assert "没有与这些实体名称匹配的安全事件" not in facts
    assert "不否定本条已记录的安全事实" in facts
    assert safety.evidence[0]["table"] == "intel_event"
    assert safety.evidence[0]["key"] == "ev_eafbccc4d0e4f7f8364abbc4"
    assert "res.cfm?id=224189" in safety.evidence[0]["source_url"]
    questions = " ".join(sections["open_questions"].facts)
    assert "相关安全信号：" not in questions
    assert "查过没有" not in " ".join(safety.facts)
    save_report(radar, record, kind="event")
    html = detail_body(radar, "ev_eafbccc4d0e4f7f8364abbc4")
    assert html is not None
    assert "相关安全信号" in html and "有证据" in html
    assert "本条事件本身即安全事件" in html
    assert '<a href="/intel/ev_eafbccc4d0e4f7f8364abbc4"' in html


def test_additional_matching_safety_events_are_listed_after_self(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " status TEXT, event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL,"
                " entities_json TEXT, evidence_json TEXT, extra_json TEXT)")
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", [
        ("ev_self", "safety_event", "Acme Medical recall Device X", "", "completed", "2026-12-08",
         "2026-12-08T10:00:00+00:00", "openfda_recall", 0.7,
         json.dumps([{"name": "Acme Medical", "role": "manufacturer"}]), "[]", "{}"),
        ("ev_other", "safety_event", "Acme Medical recall Device Y", "", "completed", "2026-12-09",
         "2026-12-09T10:00:00+00:00", "openfda_recall", 0.7,
         json.dumps([{"name": "Acme Medical", "role": "manufacturer"}]), "[]", "{}"),
    ])
    con.commit(); con.close()
    ref = tmp_path / "reference.db"
    con = sqlite3.connect(ref)
    con.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
    """)
    con.commit(); con.close()
    record = event_research(radar, ref, "ev_self")
    safety = {s.section_id: s for s in record.sections}["related_safety"]
    assert safety.status == PRESENT
    assert safety.facts[0].startswith("本条事件本身即安全事件：")
    assert safety.facts[1].startswith("除本条外，")
    assert "1 条安全事件" in safety.facts[1]
    assert any("ev_other" in fact for fact in safety.facts[2:])
    assert [e["table"] for e in safety.evidence[:2]] == ["intel_event", "intel_event"]
    assert safety.evidence[0]["key"] == "ev_self" and safety.evidence[1]["rows"] == 1


def test_safety_event_without_company_entity_still_records_self(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " status TEXT, event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL,"
                " entities_json TEXT, evidence_json TEXT, extra_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
        "ev_reg_only", "safety_event", "美国 FDA · 安全警示（仅监管机构实体）", "", "completed",
        "2026-12-20", "2026-12-20T10:00:00+00:00", "openfda_recall", 0.7,
        json.dumps([{"name": "美国 FDA", "role": "regulator"}]), "[]", "{}"))
    con.commit(); con.close()
    ref = tmp_path / "reference.db"
    con = sqlite3.connect(ref)
    con.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
    """)
    con.commit(); con.close()
    record = event_research(radar, ref, "ev_reg_only")
    safety = {s.section_id: s for s in record.sections}["related_safety"]
    assert safety.status == PRESENT
    assert safety.facts[0].startswith("本条事件本身即安全事件：")
    assert "通告信息边界，不否定本条已记录的安全事实" in safety.facts[1]
    assert safety.evidence == [{"table": "intel_event", "key": "ev_reg_only",
                                "fields": ["event_type", "title", "event_date", "source_id"]}]