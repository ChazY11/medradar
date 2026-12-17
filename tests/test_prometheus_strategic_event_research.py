"""PROMETHEUS Round 6: strategic events (acquisition/licensing/product_launch) get event-keyed research records."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar import cli, research_queue
from medradar.radar.research import ABSENT, PRESENT, event_research
from medradar.radar.research_tasks import candidates, is_medtech_strategic_event


def _radar(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " status TEXT, event_date TEXT, source_published_at TEXT, first_detected_at TEXT,"
                " importance REAL, confidence REAL, source_id TEXT, entities_json TEXT,"
                " evidence_json TEXT, extra_json TEXT, updated_at TEXT)")
    rows = [
        ("ev_acq", "acquisition", "Acme Medical 收购 Target Robotics", "Acme acquires Target", "completed",
         "2026-12-10", "2026-12-10", "2026-12-10T10:00:00+00:00", 0.75, 0.8, "sec_edgar",
         json.dumps([{"name": "Acme Medical", "role": "acquirer"}, {"name": "Target Robotics", "role": "target"}]),
         json.dumps([{"url": "https://www.sec.gov/example", "quote": "Acme acquires Target Robotics"}]),
         json.dumps({"form": "8-K"}), "2026-12-10T10:00:00+00:00"),
        ("ev_reg", "regulatory_approval", "Acme Medical 获 510(k) 清关 K260821：Device X", "", "completed",
         "2026-12-05", "2026-12-05", "2026-12-14T10:00:00+00:00", 0.55, 0.9, "openfda_510k",
         json.dumps([{"name": "Acme Medical", "role": "manufacturer"}]),
         json.dumps([{"url": "https://api.fda.gov/device/510k.json?search=k_number:K260821"}]),
         json.dumps({"k_number": "K260821", "device_name": "Device X"}), "2026-12-14T10:00:00+00:00"),
        ("ev_saf", "safety_event", "Acme Medical recall of Device X", "", "announced",
         "2026-12-08", "2026-12-08", "2026-12-08T10:00:00+00:00", 0.6, 0.8, "openfda_recall",
         json.dumps([{"name": "Acme Medical", "role": "recalling_firm"}]), "[]", "{}", "2026-12-08T10:00:00+00:00"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return path


def _reference(tmp_path):
    path = tmp_path / "reference.db"
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
    """)
    con.commit()
    con.close()
    return path


def test_strategic_event_becomes_an_event_keyed_research_record(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    record = event_research(radar, reference, "ev_acq")
    by_id = {section.section_id: section for section in record.sections}
    assert [s.section_id for s in record.sections] == [
        "event", "entities", "related_regulatory", "related_safety", "patents", "papers", "open_questions"]
    assert by_id["event"].status == PRESENT
    assert "Acme Medical" in " ".join(by_id["entities"].facts)
    assert by_id["related_regulatory"].status == PRESENT
    assert "K260821" in " ".join(by_id["related_regulatory"].facts)
    assert by_id["related_safety"].status == PRESENT
    assert by_id["patents"].status in (PRESENT, ABSENT)


def test_strategic_candidates_are_opt_in_and_keyed_by_event_id(tmp_path):
    radar = _radar(tmp_path)
    default = candidates(radar, limit=20, since_days=90)
    assert [c["subject"] for c in default] == ["K260821"]
    withs = candidates(radar, limit=20, since_days=90, include_strategic=True)
    subjects = {c["subject"]: c["kind"] for c in withs}
    assert subjects["ev_acq"] == "event_research"
    assert subjects["K260821"] == "device_research"


def test_research_run_writes_an_event_kind_report_for_event_tasks(tmp_path, monkeypatch):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    research_queue.heartbeat(str(radar), "node-1")
    queued = research_queue.enqueue(str(radar), kind="event_research", subject="ev_acq",
                                   label="Acme Medical 收购 Target Robotics", priority=40,
                                   dedupe_key="event_research|ev_acq|live")
    assert queued.ok and queued.reason == "queued", queued
    args = type("Args", (), {"data_dir": None, "reference": str(reference), "limit": 5, "node": "node-1", "json": False})()
    assert cli.cmd_research_run(args) == 0
    con = sqlite3.connect(radar)
    row = con.execute("SELECT kind, subject FROM research_report ORDER BY generated_at DESC LIMIT 1").fetchone()
    con.close()
    assert row == ("event", "ev_acq")


def test_newswire_strategic_event_needs_a_device_signal():
    noise = {"source_id": "news_prnews_health", "event_type": "licensing",
             "title": "Ford reaches American Red Cross Mission Leader status", "summary": ""}
    device = {"source_id": "news_prnews_health", "event_type": "product_launch",
              "title": "Medline UNITE launches IMX Fibula Nail System", "summary": "received 510(k) clearance"}
    sec = {"source_id": "sec_edgar", "event_type": "acquisition", "title": "Acme 收购 Target", "summary": ""}
    assert is_medtech_strategic_event(noise) is False
    assert is_medtech_strategic_event(device) is True
    assert is_medtech_strategic_event(sec) is True


def test_candidates_drop_non_device_newswire_events(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " event_date TEXT, first_detected_at TEXT, importance REAL, confidence REAL,"
                " entities_json TEXT, evidence_json TEXT, source_id TEXT)")
    day = "2026-12-10"
    rows = [
        ("ev_noise", "licensing", "Ford reaches American Red Cross Mission Leader status", "", day, day,
         0.5, 0.9, "[]", "[]", "news_prnews_health"),
        ("ev_keep", "product_launch", "Medline UNITE launches IMX Fibula Nail System", "received 510(k) clearance",
         day, day, 0.35, 0.9, "[]", "[]", "news_prnews_health"),
        ("ev_sec", "acquisition", "Acme 收购 Target", "", day, day, 0.6, 0.9, "[]", "[]", "sec_edgar"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    found = candidates(str(path), limit=10, since_days=90, include_strategic=True)
    subjects = {c["subject"] for c in found}
    assert subjects == {"ev_keep", "ev_sec"}


def test_safety_event_becomes_an_event_research_candidate_and_record(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    found = candidates(radar, limit=20, since_days=90, include_strategic=True)
    kinds = {c["subject"]: c["kind"] for c in found}
    assert kinds.get("ev_saf") == "event_research"
    record = event_research(radar, reference, "ev_saf")
    by_id = {section.section_id: section for section in record.sections}
    assert by_id["event"].status == PRESENT
    assert by_id["entities"].status == PRESENT
    assert "Acme Medical" in " ".join(by_id["entities"].facts)


def test_event_research_shows_salient_extra_fields(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("UPDATE intel_event SET extra_json = ? WHERE event_id = 'ev_saf'",
                (json.dumps({"recall_number": "Z-1234-2026", "product": "Device X", "root_cause": "battery"}),))
    con.commit()
    con.close()
    record = event_research(radar, reference, "ev_saf")
    facts = " ".join({s.section_id: s for s in record.sections}["event"].facts)
    assert "关键字段" in facts
    assert "recall_number=Z-1234-2026" in facts
    assert "product=Device X" in facts
    assert "root_cause=battery" in facts


def test_placeholder_manufacturer_is_not_reported_as_an_entity(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("UPDATE intel_event SET entities_json = ? WHERE event_id = 'ev_saf'",
                (json.dumps([{"name": "（无厂商）", "role": "manufacturer"}]),))
    con.commit()
    con.close()
    record = event_research(radar, reference, "ev_saf")
    entities = {s.section_id: s for s in record.sections}["entities"]
    assert entities.status == ABSENT
    assert not entities.facts


def test_fsn_regulator_notice_entities_use_issuer_for_related_matching(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("UPDATE intel_event SET entities_json = ?, extra_json = ? WHERE event_id = 'ev_saf'",
                (json.dumps([{"name": "德国 BfArM", "role": "regulator"},
                             {"name": "bfarm_fsn:123", "role": "notice"}]),
                 json.dumps({"issuer": "Acme Medical, Inc.", "product": "Device X"})))
    con.commit()
    con.close()
    record = event_research(radar, reference, "ev_saf")
    sections = {section.section_id: section for section in record.sections}
    assert sections["related_regulatory"].status == PRESENT
    assert "K260821" in " ".join(sections["related_regulatory"].facts)
    assert not any("BfArM" in fact for fact in sections["related_regulatory"].facts)


def test_investment_event_becomes_an_event_research_candidate(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_inv", "investment", "Acme Medical 获 NIH 资助 · MRI project", "grant", "announced",
                 "2026-12-12", "2026-12-12", "2026-12-12T10:00:00+00:00", 0.7, 0.8, "nih_reporter",
                 json.dumps([{"name": "Acme Medical", "role": "grantee"}]), "[]",
                 json.dumps({"award_amount_usd": 1500000, "project_num": "1R43EB000001-01"}),
                 "2026-12-12T10:00:00+00:00"))
    con.commit()
    con.close()
    found = candidates(radar, limit=20, since_days=90, include_strategic=True)
    mapping = {c["subject"]: c["kind"] for c in found}
    assert mapping["ev_inv"] == "event_research"
    record = event_research(radar, reference, "ev_inv")
    sections = {s.section_id: s for s in record.sections}
    assert sections["event"].status == PRESENT
    assert "award_amount_usd=1500000" in " ".join(sections["event"].facts)


def test_corporate_change_needs_material_importance(tmp_path):
    radar = _radar(tmp_path)
    con = sqlite3.connect(radar)
    for eid, imp in (("ev_corp_low", 0.45), ("ev_corp_high", 0.5)):
        con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (eid, "corporate_change", f"Acme Medical {eid}", "", "announced",
                     "2026-12-12", "2026-12-12", "2026-12-12T10:00:00+00:00", imp, 0.8, "sec_edgar",
                     json.dumps([{"name": "Acme Medical", "role": "company"}]), "[]", "{}",
                     "2026-12-12T10:00:00+00:00"))
    con.commit()
    con.close()
    found = candidates(radar, limit=50, since_days=90, include_strategic=True)
    subjects = {c["subject"] for c in found}
    assert "ev_corp_low" not in subjects
    assert "ev_corp_high" in subjects
    assert is_medtech_strategic_event({"event_type": "corporate_change", "importance": 0.45}) is False
    assert is_medtech_strategic_event({"event_type": "corporate_change", "importance": 0.5}) is True


def test_nih_intramural_grants_are_excluded_from_event_research():
    intramural = {"event_type": "investment", "source_id": "nih_reporter",
                  "title": "NATIONAL INSTITUTE ON DRUG ABUSE 获 NIH 资助",
                  "extra_json": json.dumps({"project_num": "1ZIADA000469-23"})}
    extramural = {"event_type": "investment", "source_id": "nih_reporter",
                  "title": "UNIVERSITY OF CALIFORNIA, SAN DIEGO 获 NIH 资助",
                  "extra_json": json.dumps({"project_num": "3R01HL162671-05S1"})}
    assert is_medtech_strategic_event(intramural) is False
    assert is_medtech_strategic_event(extramural) is True


def test_procurement_award_becomes_event_research_with_contract_facts(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_proc", "procurement_award",
                 "PHILIPS NORTH AMERICA LLC 获得 Department of Veterans Affairs 的采购合同 $1,535,509",
                 "", "announced", "2026-12-12", "2026-12-12", "2026-12-12T10:00:00+00:00", 0.7, 0.8,
                 "usaspending_procurement",
                 json.dumps([{"name": "CONT_AWD_123", "role": "contract"},
                             {"name": "PHILIPS NORTH AMERICA LLC", "role": "supplier"},
                             {"name": "Department of Veterans Affairs", "role": "buyer"}]),
                 "[]",
                 json.dumps({"contract_value": 1535508.74, "company_key": "philips",
                             "product_category": "IRRADIATION APPARATUS MANUFACTURING"}),
                 "2026-12-12T10:00:00+00:00"))
    con.commit()
    con.close()
    found = candidates(radar, limit=20, since_days=90, include_strategic=True)
    mapping = {c["subject"]: c["kind"] for c in found}
    assert mapping.get("ev_proc") == "event_research"
    record = event_research(radar, reference, "ev_proc")
    sections = {s.section_id: s for s in record.sections}
    event_facts = " ".join(sections["event"].facts)
    assert "contract_value=1535508.74" in event_facts
    assert "company_key=philips" in event_facts
    assert "PHILIPS NORTH AMERICA LLC（supplier）" in " ".join(sections["entities"].facts)


def test_low_importance_procurement_award_is_gated():
    assert is_medtech_strategic_event({"event_type": "procurement_award", "source_id": "usaspending_procurement",
                                       "importance": 0.45}) is False
    assert is_medtech_strategic_event({"event_type": "procurement_award", "source_id": "usaspending_procurement",
                                       "importance": 0.5}) is True


def test_procurement_company_key_matches_regulatory_events(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_proc_key", "procurement_award",
                 "STRYKER SALES, LLC 获得 Department of Veterans Affairs 的采购合同 $2,575,483",
                 "", "announced", "2026-12-12", "2026-12-12", "2026-12-12T10:00:00+00:00", 0.7, 0.8,
                 "usaspending_procurement",
                 json.dumps([{"name": "CONT_AWD_123", "role": "contract"},
                             {"name": "STRYKER SALES, LLC", "role": "supplier"},
                             {"name": "Department of Veterans Affairs", "role": "buyer"}]),
                 "[]", json.dumps({"contract_value": 2575482.68, "company_key": "stryker"}),
                 "2026-12-12T10:00:00+00:00"))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_stryker_reg", "regulatory_approval",
                 "Stryker Corporation 获 510(k) 清关 K269999：Device Y", "", "completed",
                 "2026-12-05", "2026-12-05", "2026-12-14T10:00:00+00:00", 0.55, 0.9, "openfda_510k",
                 json.dumps([{"name": "Stryker Corporation", "role": "manufacturer"}]), "[]",
                 json.dumps({"k_number": "K269999"}), "2026-12-14T10:00:00+00:00"))
    con.commit()
    con.close()
    record = event_research(radar, reference, "ev_proc_key")
    related = {s.section_id: s for s in record.sections}["related_regulatory"]
    assert related.status == PRESENT
    assert "K269999" in " ".join(related.facts)


def test_regulatory_approval_without_kp_number_becomes_event_research(tmp_path):
    radar = _radar(tmp_path)
    reference = _reference(tmp_path)
    con = sqlite3.connect(radar)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_cn_reg", "regulatory_approval",
                 "康泰医学（300869）：关于获得医疗器械注册证的公告",
                 "公司取得医疗器械注册证，产品为血氧仪。", "announced", "2026-12-12", "2026-12-12",
                 "2026-12-12T10:00:00+00:00", 0.55, 0.8, "cninfo_announcements",
                 json.dumps([{"name": "康泰医学", "role": "issuer"}]), "[]",
                 json.dumps({"market": "CN"}), "2026-12-12T10:00:00+00:00"))
    con.commit()
    con.close()
    found = candidates(radar, limit=50, since_days=90, include_strategic=True)
    mapping = {c["subject"]: c["kind"] for c in found}
    assert mapping.get("ev_cn_reg") == "event_research"
    record = event_research(radar, reference, "ev_cn_reg")
    sections = {s.section_id: s for s in record.sections}
    assert sections["event"].status == PRESENT
    assert "康泰医学" in " ".join(sections["entities"].facts)
    assert is_medtech_strategic_event({"event_type": "regulatory_approval", "source_id": "cninfo_announcements",
                                       "importance": 0.45}) is False
