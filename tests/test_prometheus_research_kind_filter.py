"""PROMETHEUS Round 13: /research can be filtered to device or event research records."""
from __future__ import annotations

import sqlite3

from medradar.radar.research_pages import count, index_body, reports


def _db(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE research_report (report_id TEXT PRIMARY KEY, task_id TEXT, kind TEXT, subject TEXT,"
                " title TEXT, generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    rows = [
        ("r1", None, "device", "K260821", "DEVICE TITLE", "2026-12-17T01:00:00+00:00", "[]", 3, 4, 2),
        ("r2", None, "event", "ev_abc", "EVENT TITLE", "2026-12-17T02:00:00+00:00", "[]", 4, 3, 2),
        ("r3", None, "device", "K260821", "DEVICE TITLE", "2026-12-16T01:00:00+00:00", "[]", 1, 6, 0),
    ]
    con.executemany("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    return path


def test_reports_and_count_filter_by_kind(tmp_path):
    db = _db(tmp_path)
    assert count(db) == 2
    assert count(db, kind="event") == 1
    assert count(db, kind="device") == 1
    assert [r["subject"] for r in reports(db, kind="event")] == ["ev_abc"]
    assert [r["subject"] for r in reports(db, kind="device")] == ["K260821"]


def test_index_body_offers_kind_tabs_and_filters_rows(tmp_path):
    db = _db(tmp_path)
    html = index_body(db, kind="event")
    assert "EVENT TITLE" in html and "DEVICE TITLE" not in html
    assert "共有 <b>1</b> 份研究记录（事件研究）" in html
    assert "href=\"/research?kind=device\"" in html
    assert "<b>事件研究</b>（1）" in html
    assert "设备研究</a>（1）" in html
    both = index_body(db)
    assert "EVENT TITLE" in both and "DEVICE TITLE" in both
