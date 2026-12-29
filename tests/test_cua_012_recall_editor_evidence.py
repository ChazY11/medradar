"""CUA-012 (2026-12-29): daily recall editorial input/guard must use collected official FDA facts."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location("daily_collect_cua012", ROOT / "tools" / "daily_collect.py")
dc = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(dc)

REASON = ("When excessive network jitter occurs between a DMS Server and the Master Server, there is a low probability "
          "that a WorkStation running certain affected software versions may disconnect from that DMS Server and clear its "
          "patient monitoring devices without an alarm or prompt, resulting in those devices not being monitored at the "
          "WorkStation until manually reconnected. Patient monitoring devices continue to provide bedside monitoring and generate alarms.")
ACTION = ("On November 16, 2026 URGENT Medical Device Recall letters were sent to customers. Actions to be taken: "
          "- If a WS disconnects from the DMS Server, promptly verify patient status and have authorized personnel manually "
          "reconnect WorkStation to the DMS Server and the patient monitoring devices. - Increase patient surveillance as clinically appropriate. "
          "- Mindray will contact you to arrange the installation of the software update.")
PRODUCT = ("BeneVision Central Monitoring System (CMS) / Distributed Monitoring System (DMS); Model/Catalog Number: "
           "115-050935-00, E115-050935-00; Software Version: 05.00.00.01 through 05.01.01.01;")


def _item():
    return {"title": "FDA 召回：Mindray DS USA, Inc. — BeneVision Central Monitoring System (CMS)",
            "summary": "厂商发起：2026-11-16；召回原因：When excessive network jitter occurs…", "source": "FDA 召回",
            "kind": "regulatory", "company": "Mindray DS USA, Inc.", "identifier": "recall:Z-0739-2027",
            "source_reason_for_recall": REASON, "source_action": ACTION,
            "source_root_cause_description": "Software design", "source_product_quantity": "2944",
            "source_product_description": PRODUCT}


class _Response:
    def __init__(self, content):
        self.content = json.dumps({"choices": [{"message": {"content": json.dumps({"items": [content]}, ensure_ascii=False)}}],
                                   "usage": {"prompt_tokens": 10, "completion_tokens": 10}}).encode("utf-8")
    def read(self, *_args):
        return self.content
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False


def _run_enrich(monkeypatch, answer, item=None):
    captured = {}
    def fake_urlopen(request, timeout=90):
        captured["body"] = json.loads(request.data.decode("utf-8"))
        return _Response(answer)
    monkeypatch.setattr(dc.urllib.request, "urlopen", fake_urlopen)
    items, report = dc.enrich_with_llm([item or _item()], key="test-key", model="test-model")
    return items[0], report, captured["body"]


def test_recall_source_preserves_official_reason_action_quantity_versions(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE observation (observation_id TEXT, source TEXT, official_identifier TEXT, source_url TEXT, published_at TEXT, first_observed_at TEXT, latest_version_id TEXT)")
    con.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?)", ("o1", "openfda_recall", "Z-0739-2027", "https://example.test/recall", "2026-12-22", "2026-12-25T08:36:39+00:00", "v1"))
    payload = {"product_res_number": "Z-0739-2027", "recalling_firm": "Mindray DS USA, Inc.", "product_description": PRODUCT,
               "post": "2026-12-22", "event_date_posted": "2026-12-22", "event_date_initiated": "2026-11-16",
               "reason_for_recall": REASON, "action": ACTION, "root_cause_description": "Software design",
               "product_quantity": 2944, "product_code": "MSX", "cfres_id": "224189"}
    con.execute("INSERT INTO observation_version VALUES (?,?)", ("v1", json.dumps(payload)))
    con.commit(); con.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = dc.source_openfda_recall("2026-12-29")
    assert len(items) == 1
    item = items[0]
    assert item["source_reason_for_recall"] == REASON
    assert item["source_action"] == ACTION and "software update" in item["source_action"]
    assert item["source_root_cause_description"] == "Software design"
    assert item["source_product_quantity"] == "2944"
    assert "05.00.00.01" in item["source_product_description"] and "05.01.01.01" in item["source_product_description"]


def test_editorial_evidence_includes_official_fields_and_accepts_their_terms():
    item = _item()
    evidence = dc._editorial_evidence(item)
    assert "excessive network jitter" in evidence and "manually reconnect" in evidence and "Software design" in evidence
    assert dc._ungrounded("WorkStation 可能断连且无 alarm/prompt", evidence) == []
    row = dc._model_payload_item(3, item)
    assert row["i"] == 3
    assert "excessive network jitter" in row["official_reason_for_recall"]
    assert "manually reconnect" in row["official_action_taken"]
    assert row["official_root_cause"] == "Software design"
    assert row["official_product_quantity"] == "2944"
    assert "05.01.01.01" in row["official_product_description"]


def test_exact_cua012_gap_is_contradicted_while_real_unknown_survives():
    item = _item()
    assert dc._contradicted_recall_gap("抖动导致的具体失效与患者风险未说明", item) is True
    assert dc._contradicted_recall_gap("失效机制未说明", item) is True
    assert dc._contradicted_recall_gap("实际患者伤害报告数未说明", item) is False
    assert dc._contradicted_recall_gap("是否已在中国注册未知", item) is False
    assert dc._contradicted_recall_gap("具体失效未说明", {"title": "FDA recall"}) is False
    assert dc._contradicted_recall_gap("具体失效未说明", {"source_reason_for_recall": "short"}) is False


def test_enrich_sends_official_text_and_drops_cua012_unknown(monkeypatch):
    answer = {"i": 0, "kind": "regulatory", "summary": "迈瑞BeneVision因网络抖动召回", "importance": 4,
              "why": "软件设计使特定版本 WorkStation 低概率断连并清除显示，床旁仍继续监护报警",
              "unknown": "抖动导致的具体失效与患者风险未说明"}
    item, report, body = _run_enrich(monkeypatch, answer)
    user = body["messages"][1]["content"]
    assert "official_reason_for_recall" in user and "excessive network jitter" in user
    assert "official_action_taken" in user and "manually reconnect" in user
    assert "official_product_quantity" in user and "2944" in user
    assert "不得把原文已经说明的失效机制" in user
    assert item["analysis"].startswith("软件设计使特定版本 WorkStation")
    assert not item.get("unknown")
    assert item["unknown_dropped"].startswith("官方召回原文")
    assert report["dropped_contradicted_recall"] == 1
    assert report["used"] is True


def test_genuine_patient_injury_report_count_gap_is_kept(monkeypatch):
    answer = {"i": 0, "kind": "regulatory", "summary": "迈瑞BeneVision因网络抖动召回", "importance": 4,
              "why": "软件设计使 WorkStation 可能断连并清除显示", "unknown": "实际患者伤害报告数未说明"}
    item, report, _body = _run_enrich(monkeypatch, answer)
    assert item["unknown"] == "实际患者伤害报告数未说明"
    assert not item.get("unknown_dropped")
    assert "dropped_contradicted_recall" not in report


def test_daily_page_explains_recall_retraction_not_generic_missing_token():
    from medradar.radar import daily
    out = daily._judgement_block({"unknown_dropped": "官方召回原文已说明具体失效原因与措施，模型仍写成未知"})
    assert "这一句不采用" in out
    assert "官方召回原文已经说明具体失效原因或措施" in out and "以原文为准" in out
    assert "标题里没有" not in out