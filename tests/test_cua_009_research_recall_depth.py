"""CUA-009 extension: event research dossiers consume official recall payload facts too."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import event_research

REASON = ("When excessive network jitter occurs between a DMS Server and the Master Server, there is a low probability "
          "that a WorkStation running certain affected software versions may disconnect from that DMS Server and clear its "
          "patient monitoring devices without an alarm or prompt, resulting in those devices not being monitored at the "
          "WorkStation until manually reconnected. Patient monitoring devices continue to provide bedside monitoring and generate alarms.")
ACTION = ("On November 16, 2026 URGENT Medical Device Recall letters were sent to customers. Actions to be taken: "
          "- promptly verify patient status and have authorized personnel manually reconnect WorkStation. "
          "- Increase patient surveillance as clinically appropriate. - Mindray will contact you to arrange the installation of the software update.")
PRODUCT = ("BeneVision Central Monitoring System (CMS) / Distributed Monitoring System (DMS); Model/Catalog Number: 115-050935-00; "
           "Software Version: 05.00.00.01 through 05.01.01.01;")


def _ref(tmp_path):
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
    con.commit(); con.close(); return path


def _event_db(tmp_path, *, with_observation=True, stored_id="Z-0739-2027"):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, status TEXT, event_date TEXT, first_detected_at TEXT, source_id TEXT, importance REAL, entities_json TEXT, evidence_json TEXT, extra_json TEXT)")
    payload = {"product_res_number": stored_id, "res_event_number": "100425", "cfres_id": "224189",
               "recalling_firm": "Mindray DS USA, Inc.", "recall_status": "Open, Classified",
               "root_cause_description": "Software design", "product_quantity": 2944, "product_description": PRODUCT,
               "reason_for_recall": REASON, "action": ACTION, "distribution_pattern": "US Nationwide distribution.",
               "k_numbers": ["K242728"]}
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
        "ev_z", "safety_event", "Mindray DS USA, Inc. 召回 BeneVision（Z-0739-2027）", "FDA 召回 · 原因：Software design",
        "completed", "2026-11-16", "2026-12-25T08:36:39+00:00", "openfda_recall", 0.7,
        json.dumps([{"name": "Mindray DS USA, Inc.", "role": "manufacturer"}]), "[]",
        json.dumps({"recall_number": "Z-0739-2027", "root_cause": "Software design", "product_code": "MSX"})))
    if with_observation:
        con.execute("CREATE TABLE observation(observation_id TEXT, source TEXT, source_record_id TEXT, official_identifier TEXT, latest_version_id TEXT)")
        con.execute("CREATE TABLE observation_version(version_id TEXT, payload TEXT)")
        con.execute("INSERT INTO observation VALUES (?,?,?,?,?)", ("obs-z", "openfda_recall", "recall:"+stored_id, stored_id, "v1"))
        con.execute("INSERT INTO observation_version VALUES (?,?)", ("v1", json.dumps(payload)))
    con.commit(); con.close(); return path


def test_event_research_includes_official_recall_depth_and_observation_evidence(tmp_path):
    radar = _event_db(tmp_path); ref = _ref(tmp_path)
    record = event_research(radar, ref, "ev_z")
    event = {s.section_id: s for s in record.sections}["event"]
    facts = " ".join(event.facts)
    assert "FDA召回原文要点：" in facts and "涉及数量 2,944（FDA product_quantity）" in facts
    assert "召回状态 Open, Classified" in facts and "原因分类 Software design" in facts and "CFRES 224189" in facts
    assert "关联510(k)：K242728" in facts and "分发范围：US Nationwide distribution." in facts
    assert "受影响产品、型号与软件版本（FDA product_description 原文）" in facts and "05.00.00.01 through 05.01.01.01" in facts
    assert "风险机制（FDA reason_for_recall 原文）" in facts and "without an alarm or prompt" in facts and "bedside monitoring" in facts
    assert "已通知的纠正措施（FDA action 原文）" in facts and "manually reconnect WorkStation" in facts and "arrange the installation of the software update" in facts
    assert any(e.get("table") == "observation_version" and e.get("key") == "obs-z" and e.get("official_identifier") == "Z-0739-2027" for e in event.evidence)


def test_event_research_does_not_attach_payload_for_wrong_recall_number(tmp_path):
    radar = _event_db(tmp_path, stored_id="Z-9999-2027"); ref = _ref(tmp_path)
    record = event_research(radar, ref, "ev_z")
    event = {s.section_id: s for s in record.sections}["event"]
    facts = " ".join(event.facts)
    assert "FDA召回原文要点" not in facts and "without an alarm or prompt" not in facts
    assert all(e.get("table") != "observation_version" for e in event.evidence)


def test_event_research_falls_back_when_observation_tables_absent(tmp_path):
    radar = _event_db(tmp_path, with_observation=False); ref = _ref(tmp_path)
    record = event_research(radar, ref, "ev_z")
    event = {s.section_id: s for s in record.sections}["event"]
    assert event.status == "present" and "Z-0739-2027" in " ".join(event.facts)
    assert "FDA召回原文要点" not in " ".join(event.facts)
    assert [e.get("table") for e in event.evidence] == ["intel_event"]