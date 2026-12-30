"""PHASE III P0 (2026-12-29): complete event library + identifier trace.

Z-0739-2027 was ingested on 2026-12-25 but never reached the daily brief because of the recall lane quota.
/events must list it regardless of any daily quota, and /events/trace must walk observation → admission →
intel_event → daily and say which step it reached.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from medradar.radar import event_library as EL


def _seed(root: Path) -> None:
    con = sqlite3.connect(root / "radar.db")
    con.execute("CREATE TABLE observation (observation_id TEXT, source TEXT, source_record_id TEXT, record_type TEXT,"
                " official_identifier TEXT, title TEXT, source_url TEXT, first_observed_at TEXT, published_at TEXT, latest_version_id TEXT)")
    con.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    con.execute("CREATE TABLE observation_admission (observation_id TEXT, tier TEXT, category TEXT, score REAL, decision TEXT, reasons TEXT)")
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, status TEXT, title TEXT, summary TEXT,"
                " event_date TEXT, event_date_precision TEXT, source_published_at TEXT, first_detected_at TEXT,"
                " last_verified_at TEXT, discovery_phase TEXT, confidence REAL, importance REAL, source_id TEXT,"
                " entities_json TEXT, evidence_json TEXT, technology_tags_json TEXT, regions_json TEXT,"
                " related_events_json TEXT, extra_json TEXT, updated_at TEXT, content_signature TEXT, canonical_event_id TEXT)")
    payload = {"recalling_firm": "Mindray DS USA, Inc.", "product_res_number": "Z-0739-2027",
               "product_description": "BeneVision Central Monitoring System (CMS) / Distributed Monitoring System (DMS)",
               "reason_for_recall": "Software design", "cfres_id": "224189", "res_event_number": "100425",
               "event_date_initiated": "2026-11-16", "event_date_posted": "2026-12-22"}
    con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("76613cc8ff749377b616faad20fe5e1d", "openfda_recall", "recall:Z-0739-2027", "recall",
                 "Z-0739-2027", "BeneVision CMS/DMS", "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=224189",
                 "2026-12-25T11:43:50+00:00", "2026-12-22", "v1"))
    con.execute("INSERT INTO observation_version VALUES (?,?)", ("v1", json.dumps(payload)))
    con.execute("INSERT INTO observation_admission VALUES (?,?,?,?,?,?)",
                ("76613cc8ff749377b616faad20fe5e1d", "FEED", "HIGH_RELEVANCE", 9.5, "admit", "focused company"))
    con.execute("INSERT INTO intel_event (event_id,event_type,status,title,summary,event_date,source_published_at,"
                "first_detected_at,last_verified_at,importance,source_id,evidence_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                ("ev_eafbccc4d0e4f7f8364abbc4", "safety_event", "completed",
                 "Mindray DS USA, Inc. 召回 BeneVision Central Monitoring System (CMS) / Distributed（Z-0739-2027）",
                 "FDA 召回 · 原因：Software design", "2026-11-16", "2026-12-22",
                 "2026-12-25T08:36:39+00:00", "2026-12-29T04:37:50+00:00", 9.0, "openfda_recall",
                 json.dumps([{"url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=224189"}])))
    con.execute("INSERT INTO intel_event (event_id,event_type,status,title,summary,event_date,source_published_at,"
                "first_detected_at,source_id,evidence_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("ev_other", "safety_event", "completed", "另一家公司召回", "", "2026-12-20", "2026-12-20",
                 "2026-12-21T08:00:00+00:00", "openfda_recall", "[]"))
    con.commit(); con.close()
    daily = root / "daily"; daily.mkdir()
    (daily / "2026-12-26.json").write_text(json.dumps({"date": "2026-12-26", "items": [
        {"identifier": "recall:Z-0739-2027", "title": "FDA 召回：Mindray DS USA — BeneVision", "kind": "regulatory"}]}), encoding="utf-8")
    (daily / "2026-12-27.json").write_text(json.dumps({"date": "2026-12-27", "items": [
        {"identifier": "recall:Z-1111-2027", "title": "FDA 召回：Other", "kind": "regulatory"}]}), encoding="utf-8")


def test_event_library_lists_the_mindray_recall_regardless_of_daily_quota(tmp_path, monkeypatch):
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    html = EL.events_page(q="Z-0739-2027")
    assert "完整事件库" in html and "BeneVision" in html and "ev_eafbccc4d0e4f7f8364abbc4" in html
    assert "共 1 条匹配" in html
    by_source = EL.events_page(source="openfda_recall")
    assert "BeneVision" in by_source and "共 2 条匹配" in by_source
    assert "另一家公司召回" not in EL.events_page(q="Z-0739-2027")


def test_trace_walks_observation_admission_event_daily(tmp_path, monkeypatch):
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    html = EL.trace_page(q="Z-0739-2027")
    assert "已进入每日精选" in html
    assert "命中 1 条" in html and "FEED / HIGH_RELEVANCE" in html
    assert "2026-12-26" in html and "ev_eafbccc4d0e4f7f8364abbc4" in html
    # a recall number that was ingested but never in the daily brief
    html2 = EL.trace_page(q="Z-9999-2027")
    assert "库内未发现" in html2
    assert "不代表" not in html2  # no false claim of absence beyond the store


def test_trace_accepts_fda_record_id_through_payload_fields(tmp_path, monkeypatch):
    """Round 6 real Chrome finding: an FDA record/event number (224189 / 100425) that matches an observation must
    follow that observation's official identifier (Z-0739-2027) into daily; calling it "未进每日精选" was wrong."""
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    for q in ("224189", "100425"):
        html = EL.trace_page(q=q)
        assert "已进入每日精选" in html, q
        assert "关联编号" in html and "Z-0739-2027" in html and "2026-12-26" in html
        assert "未进每日精选" not in html.replace("已入库但未进每日精选", "")


def test_trace_from_event_id_reaches_its_observation_and_daily_brief(tmp_path, monkeypatch):
    """Real Chrome 2026-12-29: the detail page's "追踪此事件编号" link passes ev_...; the daily item carries a
    different event_id, so substring-only lookup concluded "已入库但未进每日精选" for an event in the brief."""
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    html = EL.trace_page(q="ev_eafbccc4d0e4f7f8364abbc4")
    assert "已进入每日精选" in html
    assert "关联编号" in html and "Z-0739-2027" in html
    assert "openfda_recall · Z-0739-2027" in html          # observation found through the identifier
    assert "FEED / HIGH_RELEVANCE" in html                 # admission record found too
    assert "2026-12-26" in html
    # an event with no identifiers in title/evidence stays a clean "未进每日精选" rather than inventing a link
    lonely = EL.trace_page(q="ev_other")
    assert "已入库但未进每日精选" in lonely and "关联编号" not in lonely


def test_trace_times_are_beijing_and_have_no_raw_offset(tmp_path, monkeypatch):
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    html = EL.trace_page(q="Z-0739-2027")
    assert "首次观察 2026-12-25 19:43（北京时间）" in html
    assert "首次发现 2026-12-25 16:36（北京时间）" in html
    assert "+00:00" not in html


def test_trace_explains_event_first_seen_before_matched_observation_without_rewriting_time(tmp_path, monkeypatch):
    """R189 real Chrome follow-up: API discovery wrote the event at16:36 before ObservationLedger
    registered the same recall at19:43. The numbered layers are verification levels, not a false
    chronological promise. Both original timestamps stay intact and the mixed-clock case is named."""
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    html = EL.trace_page(q="Z-0739-2027")
    assert 'role="note"' in html and "时间口径说明" in html
    assert "事件记录「首次发现」2026-12-25 16:36（北京时间）" in html
    assert "早于匹配观察的「首次观察」2026-12-25 19:43（北京时间）" in html
    assert "步骤编号表示核验层次，不代表严格因果先后" in html
    assert "首次发现 2026-12-25 16:36（北京时间）" in html
    assert "首次观察 2026-12-25 19:43（北京时间）" in html

    # Control: a normal observation-first trace needs no caveat.
    con = sqlite3.connect(tmp_path / "radar.db")
    con.execute("UPDATE intel_event SET first_detected_at='2026-12-25T12:30:00+00:00'"
                " WHERE event_id='ev_eafbccc4d0e4f7f8364abbc4'")
    con.commit(); con.close()
    normal = EL.trace_page(q="Z-0739-2027")
    assert "时间口径说明" not in normal
    assert "首次发现 2026-12-25 20:30（北京时间）" in normal


def test_trace_marks_truncated_titles_with_an_ellipsis(tmp_path, monkeypatch):
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    long_obs = ("BeneVision Central Monitoring System (CMS) / Distributed Monitoring System (DMS); "
                "Model/Catalog Number: " + "X" * 80)
    long_event = "Mindray DS USA, Inc. 召回 " + "Y" * 120 + "（Z-0739-2027）"
    con = sqlite3.connect(tmp_path / "radar.db")
    con.execute("UPDATE observation SET title=? WHERE official_identifier='Z-0739-2027'", (long_obs,))
    con.execute("UPDATE intel_event SET title=? WHERE event_id='ev_eafbccc4d0e4f7f8364abbc4'", (long_event,))
    con.commit(); con.close()
    html = EL.trace_page(q="Z-0739-2027")
    assert long_obs[:90].rstrip() + "…" in html
    assert long_event[:100].rstrip() + "…" in html
    assert EL._clip_title("short title", 90) == "short title"


def test_event_list_marks_truncated_summaries_with_an_ellipsis(tmp_path, monkeypatch):
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    long_summary = "FDA 召回 · 原因：" + "长摘要" * 90
    con = sqlite3.connect(tmp_path / "radar.db")
    con.execute("UPDATE intel_event SET summary=? WHERE event_id='ev_other'", (long_summary,))
    con.commit(); con.close()
    html = EL.events_page(q="另一家公司")
    assert long_summary[:180].rstrip() + "…" in html
    assert EL._clip_title("short summary", 180) == "short summary"


def test_numeric_payload_id_is_not_confused_by_substring_coincidences(tmp_path, monkeypatch):
    """Real prod data 2026-12-29: 100425 also substring-matched a Crossref DOI (…2026.100425) and a dialysis product
    code (100425-10-DEX100). A pure FDA payload id must resolve by exact ids only, and only identifier-shaped
    values may be followed as related keys."""
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    con = sqlite3.connect(tmp_path / "radar.db"); con.row_factory = sqlite3.Row
    con.execute("INSERT INTO observation_version VALUES (?,?)", ("v2", json.dumps({"title": "x"})))
    con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("doirow", "crossref", "doi:10.1016/j.apro.2026.100425", "publication",
                 "DOI:10.1016/j.apro.2026.100425", "PROMIS Pain Interference", "https://doi.org/x", "2026-12-12T01:18:20+00:00", "2026-12", "v2"))
    con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("dialrow", "openfda_recall", "recall:Z-0992-2026", "recall",
                 "Z-0992-2026", "Diasol 100425-10-DEX100 Liquid Concentrate", "https://x/2", "2026-12-20T00:00:00+00:00", "2026-12-20", "v2"))
    con.commit(); con.close()
    con2 = sqlite3.connect(tmp_path / "radar.db"); con2.row_factory = sqlite3.Row
    obs = EL._match_observations(con2, "100425")
    ids = [o["observation_id"] for o in obs]
    assert ids == ["76613cc8ff749377b616faad20fe5e1d"], ids     # only the payload res_event_number match
    html = EL.trace_page(q="100425")
    assert "已进入每日精选" in html and "Z-0739-2027" in html
    assert "Z-0992-2026" not in html and "DOI" not in html and "Diasol" not in html
    assert "关联编号" in html


def test_cross_source_same_recall_keeps_two_observations_one_event(tmp_path, monkeypatch):
    """Round 34 fault simulation (cross-source update): the same recall Z-0739-2027 is also reported by a second
    source (a BfArM safety notice whose title names the recall number). Tracing the number must list BOTH
    observations, keep ONE intel_event, and still reach the daily brief; the event library must not duplicate
    the event just because two sources mention it."""
    _seed(tmp_path); monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    con = sqlite3.connect(tmp_path / "radar.db")
    con.execute("INSERT INTO observation_version VALUES (?,?)", ("vb", json.dumps({"title": "BfArM notice Z-0739-2027"})))
    con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("obs_bfarm", "bfarm_fsn", "bfarm:FSN-0739", "field_notice", "FSN-0739",
                 "Shenzhen Mindray BeneVision CMS recall Z-0739-2027 — German safety notice",
                 "https://example.test/bfarm/FSN-0739", "2026-12-28T09:00:00+00:00", "2026-12-27", "vb"))
    con.commit(); con.close()
    html = EL.trace_page(q="Z-0739-2027")
    assert "已进入每日精选" in html
    assert "命中 2 条" in html                                   # openfda_recall + bfarm_fsn observations
    assert "openfda_recall · Z-0739-2027" in html
    assert "bfarm_fsn · FSN-0739" in html
    assert "ev_other" not in html                                # the unrelated event never joins the trace
    import re as _re
    _plain = " ".join(_re.sub(r"<[^>]+>", " ", html).split())
    assert "生成事件 intel_event 命中 1 条" in _plain     # two sources did not duplicate the event
    assert "命中日期：2026-12-26" in html or "2026-12-26" in html
    # the complete event library still lists exactly one event for this recall number
    lib = EL.events_page(q="Z-0739-2027")
    assert "共 1 条匹配" in lib and lib.count("ev_eafbccc4d0e4f7f8364abbc4") >= 1
def _search_client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from medradar.radar.api import RadarService
    from medradar.radar.pages import pages_router

    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    return TestClient(pages_router(RadarService(str(tmp_path))), follow_redirects=False)


def test_unified_search_routes_recall_number_to_event_trace(tmp_path, monkeypatch):
    """CUA-002: /search?q=Z-0739-2027 answered 「没有找到」 after device lookup although the event library held it."""
    _seed(tmp_path)
    client = _search_client(tmp_path, monkeypatch)
    r = client.get("/search", params={"q": "Z-0739-2027"})
    assert r.status_code == 303
    assert r.headers["location"] == "/event-library/trace?q=Z-0739-2027"
    final = client.get(r.headers["location"])
    assert final.status_code == 200
    assert "追踪：Z-0739-2027" in final.text
    assert "已进入每日精选" in final.text
    assert "ev_eafbccc4d0e4f7f8364abbc4" in final.text
    assert "Mindray" in final.text


def test_unified_search_normalises_recall_identifier_spelling(tmp_path, monkeypatch):
    _seed(tmp_path)
    client = _search_client(tmp_path, monkeypatch)
    for q in ("z-0739-2027", "recall:Z-0739-2027", "  Z-0739-2027  "):
        r = client.get("/search", params={"q": q})
        assert r.status_code == 303, q
        assert r.headers["location"] == "/event-library/trace?q=Z-0739-2027", q


def test_unified_search_routes_event_id_to_trace(tmp_path, monkeypatch):
    _seed(tmp_path)
    client = _search_client(tmp_path, monkeypatch)
    r = client.get("/search", params={"q": "ev_eafbccc4d0e4f7f8364abbc4"})
    assert r.status_code == 303
    assert r.headers["location"] == "/event-library/trace?q=ev_eafbccc4d0e4f7f8364abbc4"


def test_unified_search_keeps_device_identifiers_on_existing_route(tmp_path, monkeypatch):
    """K / P numbers and ordinary words are not event ids; their device lookup must stay intact."""
    _seed(tmp_path)
    client = _search_client(tmp_path, monkeypatch)
    for q in ("K250854", "P230035", "Medtronic"):
        r = client.get("/search", params={"q": q})
        assert r.status_code == 303, q
        assert not r.headers["location"].startswith("/event-library"), (q, r.headers["location"])
    r = client.get("/search", params={"q": "K250854"})
    assert r.headers["location"].startswith("/device?query=K250854"), r.headers["location"]
