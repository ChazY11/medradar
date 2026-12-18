"""PROMETHEUS Round 40: /research?kind=event can filter by event type."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_experience import render_index
from medradar.radar.research_pages import count, detail_body, event_type_counts, index_body, reports


def _db(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT)")
    con.execute("CREATE TABLE research_report (report_id TEXT, task_id TEXT, kind TEXT, subject TEXT, title TEXT,"
                " generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    con.executemany("INSERT INTO intel_event VALUES (?,?)", [("ev_a", "safety_event"), ("ev_b", "regulatory_approval")])
    rows = [
        ("r1", None, "event", "ev_a", "Safety A", "2026-12-17T00:00:00+00:00", "[]", 2, 1, 1),
        ("r2", None, "event", "ev_b", "Reg B", "2026-12-16T00:00:00+00:00", "[]", 2, 1, 1),
        ("r3", None, "device", "K1", "Device K1", "2026-12-15T00:00:00+00:00", "[]", 2, 1, 1),
    ]
    con.executemany("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return db


def test_event_type_filter_and_counts(tmp_path):
    db = _db(tmp_path)
    assert [r["subject"] for r in reports(db, kind="event", event_type="safety_event")] == ["ev_a"]
    assert count(db, kind="event", event_type="safety_event") == 1
    assert event_type_counts(db) == {"safety_event": 1, "regulatory_approval": 1}


def test_index_renders_event_type_tabs_and_applies_filter(tmp_path):
    db = _db(tmp_path)
    all_html = index_body(db, kind="event")
    assert "事件类型：" in all_html and "安全事件（1）" in all_html and "监管审批（1）" in all_html
    assert "type=safety_event" in all_html and "type=regulatory_approval" in all_html
    filtered = index_body(db, kind="event", event_type="regulatory_approval")
    assert "Reg B" in filtered and "Safety A" not in filtered
    assert '<a class="tag" href="/research?kind=event&type=regulatory_approval">监管审批</a>' in filtered
    assert "监管审批（1）" in filtered


def test_all_events_count_includes_subjects_missing_intel_event(tmp_path):
    db = _db(tmp_path)
    con = sqlite3.connect(db)
    con.execute("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("r4", None, "event", "ev_missing", "Legacy Event", "2026-12-14T00:00:00+00:00", "[]", 1, 0, 0))
    con.commit()
    con.close()
    html = index_body(db, kind="event")
    assert "全部事件（3）" in html
    assert "安全事件（1）" in html and "监管审批（1）" in html
    assert count(db, kind="event", event_type="safety_event") == 1


def test_event_detail_shows_event_type_label(tmp_path):
    db = _db(tmp_path)
    html = detail_body(db, "ev_b")
    assert html is not None
    assert "事件类型 监管审批" in html
    assert "事件类型" not in (detail_body(db, "K1") or "事件类型")


def test_event_detail_links_back_to_filtered_event_type(tmp_path):
    db = _db(tmp_path)
    html = detail_body(db, "ev_b") or ""
    assert "/research?kind=event" in html
    assert "/research?kind=event&type=regulatory_approval" in html
    device_html = detail_body(db, "K1") or ""
    assert "/research?kind=event" not in device_html


def test_pager_does_not_inherit_last_row_event_type():
    rows = [{
        "subject": "ev_1", "title": "Procurement A", "facts_count": 2, "gaps_count": 1,
        "evidence_count": 1, "generated_at": "2026-12-18", "event_type": "procurement_award",
    }]
    html = render_index(rows, total=60, offset=0, limit=50, kind="event", event_type="")
    assert 'href="/research?kind=event&page=2"' in html
    assert 'pager-help' not in html and 'kind=event&type=procurement_award&page=2' not in html


def test_out_of_range_page_does_not_claim_empty_store():
    html = render_index([], total=1358, offset=5000, limit=50, kind="event", event_type="")
    assert "这一页没有记录（共 1358 份）" in html
    assert "回到第一页" in html
    assert "research_report 表为空" not in html


def test_empty_filter_result_explains_filter_not_empty_store():
    html = render_index([], total=0, offset=0, limit=50, kind="event", event_type="patent")
    assert "当前筛选条件下没有研究记录" in html
    assert "research_report 表为空" not in html


def test_kind_tab_all_count_ignores_event_type_filter(tmp_path):
    db = _db(tmp_path)
    html = index_body(db, kind="event", event_type="regulatory_approval")
    assert "全部</a>（3）" in html
    assert "设备研究</a>（1）" in html
    assert "事件研究</b>（1）" in html
