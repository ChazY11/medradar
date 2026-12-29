"""CUA-007 (2026-12-29): device-page safety events must be visible, clickable and filtered."""
from __future__ import annotations

import sqlite3
from types import SimpleNamespace

from medradar.radar.pages import _device_one_liner, _safety_events_in_ledger


def _seed(root):
    con = sqlite3.connect(root / "radar.db")
    con.executescript("""
        CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT,
            first_detected_at TEXT, source_id TEXT, extra_json TEXT);
        CREATE TABLE observation (observation_id TEXT, source_record_id TEXT);
        CREATE TABLE observation_version (observation_id TEXT, payload TEXT);
    """)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)", (
        "ev_eafbccc4d0e4f7f8364abbc4", "safety_event",
        "Mindray DS USA, Inc. 召回 BeneVision Central Monitoring System (CMS) / Distributed（Z-0739-2027）",
        "2026-12-25T08:36:39+00:00", "openfda_recall", '{"recall_number":"Z-0739-2027"}'))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)", (
        "ev_b1506a23480fefa0f993c5f4", "safety_event",
        "德国 BfArM · 现场安全通告 · Shenzhen Mindray · Central Monitoring System (BeneVision / HYPERVISOR X)",
        "2026-12-12T05:08:15+00:00", "bfarm_fsn", '{"notice_id":"54464-25"}'))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)", (
        "ev_other", "safety_event", "Medtronic · unrelated pacemaker recall",
        "2026-12-20T00:00:00+00:00", "openfda_recall", "{}"))
    con.commit()
    con.close()


def _html():
    head = SimpleNamespace(brand_name="BeneVision",
                           company_name="Shenzhen Mindray Bio-Medical Electronics Co., Ltd.",
                           product_codes=["MSX"])
    timeline = SimpleNamespace(clearances={})
    return _device_one_liner(
        head, timeline, failures=SimpleNamespace(events=9, method=""),
        trials=SimpleNamespace(trials=0, method=""), papers=SimpleNamespace(papers=0, level=""),
        patents=None, spec_count=0)


def test_safety_events_are_visible_clickable_and_filter_the_event_library(tmp_path, monkeypatch):
    _seed(tmp_path)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    total, records = _safety_events_in_ledger("BeneVision", "Shenzhen Mindray", ("MSX",), with_records=True)
    assert total == 2
    assert records[0]["event_id"] == "ev_eafbccc4d0e4f7f8364abbc4"
    assert records[0]["identifier"] == "Z-0739-2027"
    assert records[0]["source_id"] == "openfda_recall"
    html = _html()
    assert "雷达流里另有 2 条</b>相关安全事件" in html
    assert "<details" not in html
    assert "看是哪几条" not in html
    assert 'href="/event-library/ev_eafbccc4d0e4f7f8364abbc4"' in html
    assert 'href="/event-library/ev_b1506a23480fefa0f993c5f4"' in html
    assert "Z-0739-2027" in html and "编号 Z-0739-2027" in html
    assert 'href="/event-library?q=BeneVision"' in html
    assert "在完整事件库查看「BeneVision」相关事件" in html
    assert 'href="/daily"' not in html
    assert "ev_other" not in html and "unrelated pacemaker" not in html


def test_legacy_ledger_without_event_id_still_renders_title_without_broken_link(tmp_path, monkeypatch):
    con = sqlite3.connect(tmp_path / "radar.db")
    con.execute("CREATE TABLE intel_event (event_type TEXT, title TEXT, first_detected_at TEXT, extra_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?)", (
        "safety_event", "Mindray BeneVision recall Z-0739-2027", "2026-12-25T00:00:00+00:00", "{}"))
    con.commit(); con.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    html = _html()
    assert "Mindray BeneVision recall Z-0739-2027" in html
    assert "雷达流里另有 1 条</b>相关安全事件" in html
    assert "/event-library/None" not in html
    assert 'href="/event-library?q=BeneVision"' in html