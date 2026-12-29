"""CUA-009 (2026-12-29): recall event pages show labelled official facts, not raw field piles."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.intel import ledger_event_observation, ledger_event_page

EVENT_ID = "ev_eafbccc4d0e4f7f8364abbc4"
ACTION = ("On November 16, 2026 URGENT Medical Device Recall letters were sent to customers. Actions to be taken: "
          "- If a WS disconnects from the DMS Server or patient information for affected beds is no longer displayed, "
          "promptly verify patient status and have authorized personnel manually reconnect WorkStation to the DMS Server "
          "and the patient monitoring devices to the appropriate WS. - Increase patient surveillance as clinically appropriate. "
          "- Mindray will contact you to arrange the installation of the software update for the affected BeneVision DMS.")
REASON = ("When excessive network jitter occurs between a DMS Server and the Master Server, there is a low probability "
          "that a WorkStation running certain affected software versions may disconnect from that DMS Server and clear its "
          "patient monitoring devices without an alarm or prompt, resulting in those devices not being monitored at the "
          "WorkStation until manually reconnected. Patient monitoring devices continue to provide bedside monitoring and generate alarms.")
PRODUCT = ("BeneVision Central Monitoring System (CMS) / Distributed Monitoring System (DMS); "
           "Model/Catalog Number: 115-050935-00, E115-050935-00, 115-051209-00; "
           "Software Version: 05.00.00.01 through 05.01.01.01; WorkStation (WS) software versions 05.00.00.01 through 05.01.01.01;")


def _event():
    return {"event_id": EVENT_ID, "event_type": "safety_event", "title": "Mindray DS USA, Inc. 召回 BeneVision（Z-0739-2027）",
            "summary": "FDA 召回 · 原因：Software design", "event_date": "2026-11-16", "source_id": "openfda_recall",
            "importance": 0.7, "first_detected_at": "2026-12-25T08:36:39+00:00",
            "entities_json": json.dumps([{"name": "Mindray DS USA, Inc.", "role": "manufacturer"}]),
            "evidence_json": json.dumps([{"url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=224189",
                                          "source_type": "openfda_recall"}]),
            "extra_json": json.dumps({"recall_number": "Z-0739-2027", "window_days": 60, "product": PRODUCT,
                                      "root_cause": "Software design", "event_date_initiated": "2026-11-16",
                                      "event_date_posted": "2026-12-22", "recall_event_number": "100425", "cfres_id": "224189"})}


def _payload():
    return {"product_res_number": "Z-0739-2027", "res_event_number": "100425", "cfres_id": "224189",
            "recalling_firm": "Mindray DS USA, Inc.", "recall_status": "Open, Classified",
            "root_cause_description": "Software design", "product_quantity": 2944,
            "event_date_initiated": "2026-11-16", "event_date_posted": "2026-12-22", "event_date_terminated": None,
            "product_description": PRODUCT, "reason_for_recall": REASON, "action": ACTION,
            "distribution_pattern": "US Nationwide distribution.", "product_code": "MSX",
            "k_numbers": ["K242728"], "state": "NJ", "city": "Mahwah",
            "code_info": "1. WS host package (mini PC) Part Number 115-050935-00; Serial Numbers: EHQ27006405, EHQ2C006888 ..."}


def _db(tmp_path, payload=None, token="Z-0739-2027"):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.executescript("""
      CREATE TABLE observation(observation_id TEXT, source TEXT, source_record_id TEXT, official_identifier TEXT, latest_version_id TEXT);
      CREATE TABLE observation_version(version_id TEXT, payload TEXT);
    """)
    con.execute("INSERT INTO observation VALUES (?,?,?,?,?)",
                ("obs-z", "openfda_recall", "recall:" + token, token, "v1"))
    con.execute("INSERT INTO observation_version VALUES (?,?)", ("v1", json.dumps(payload or _payload())))
    con.commit(); con.close()
    return path


def test_loader_reads_exact_linked_openfda_payload_only(tmp_path):
    radar = _db(tmp_path)
    obs = ledger_event_observation(radar, _event())
    assert obs["product_res_number"] == "Z-0739-2027"
    assert obs["product_quantity"] == 2944 and "excessive network jitter" in obs["reason_for_recall"]
    wrong = dict(_event(), extra_json=json.dumps({"recall_number": "Z-9999-2027"}))
    assert ledger_event_observation(radar, wrong) == {}
    assert ledger_event_observation(radar, dict(_event(), source_id="news")) == {}


def test_event_page_renders_labelled_recall_depth_and_hides_serial_dump(tmp_path):
    radar = _db(tmp_path)
    event = _event()
    obs = ledger_event_observation(radar, event)
    html = ledger_event_page(event, observation=obs, layout=lambda title, body, active="": body)
    assert "召回详情 · FDA 原文字段" in html
    for expected in ("涉及数量（FDA product_quantity）", "2,944", "召回状态", "Open, Classified",
                     "FDA事件号", "100425", "FDA记录ID（CFRES）", "224189", "原因分类", "Software design",
                     "受影响产品、型号与软件版本（FDA product_description 原文）", "05.00.00.01", "05.01.01.01",
                     "风险机制（FDA reason_for_recall 原文）", "excessive network jitter", "without an alarm or prompt",
                     "Patient monitoring devices continue to provide bedside monitoring and generate alarms.",
                     "已通知的纠正措施（FDA action 原文）", "manually reconnect WorkStation to the DMS Server",
                     "Increase patient surveillance as clinically appropriate.", "arrange the installation of the software update",
                     "分发范围", "US Nationwide distribution.", "关联510(k)", "K242728",
                     "逐台型号/序列号/UDI 明细保留在原始 FDA 记录"):
        assert expected in html, expected
    assert "补充字段" not in html
    assert "Serial Numbers: EHQ27006405" not in html
    assert "采集检索窗口（天）：60" in html
    assert html.index("召回详情 · FDA 原文字段") < html.index("涉及实体")
    assert html.index("风险机制（FDA reason_for_recall 原文）") < html.index("已通知的纠正措施（FDA action 原文）")


def test_without_linked_payload_extra_fields_still_use_chinese_domain_labels(tmp_path):
    event = _event()
    html = ledger_event_page(event, layout=lambda title, body, active="": body)
    assert "召回详情 · FDA 原文字段" not in html
    assert "召回号：Z-0739-2027" in html
    assert "FDA事件号：100425" in html
    assert "采集检索窗口（天）：60" in html
    assert "补充字段" not in html


def test_intel_route_loads_linked_recall_payload(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from medradar.radar.api import RadarService
    from medradar.radar.pages import pages_router

    radar = _db(tmp_path)
    event = _event()
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, event_date TEXT,"
                " first_detected_at TEXT, source_id TEXT, importance REAL, confidence REAL, entities_json TEXT,"
                " evidence_json TEXT, extra_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (
        EVENT_ID, event["event_type"], event["title"], event["summary"], event["event_date"],
        event["first_detected_at"], event["source_id"], event["importance"], 0.8,
        event["entities_json"], event["evidence_json"], event["extra_json"]))
    con.commit(); con.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    client = TestClient(pages_router(RadarService(str(tmp_path))))
    response = client.get(f"/intel/{EVENT_ID}")
    assert response.status_code == 200
    assert "召回详情 · FDA 原文字段" in response.text
    assert "涉及数量（FDA product_quantity）" in response.text and "2,944" in response.text
    assert "excessive network jitter" in response.text
    assert "已通知的纠正措施（FDA action 原文）" in response.text
    assert "补充字段" not in response.text
    assert "Serial Numbers: EHQ27006405" not in response.text