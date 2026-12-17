"""PROMETHEUS Round 16: refreshing an old report must not jump it to the top of /research."""
from __future__ import annotations

import sqlite3

from medradar.radar.research_pages import reports


def test_list_orders_by_first_generation_not_last_refresh(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE research_report (report_id TEXT, task_id TEXT, kind TEXT, subject TEXT, title TEXT,"
                " generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    rows = [
        ("a-old", None, "device", "K1", "old first", "2026-12-01T00:00:00+00:00", "[]", 1, 1, 1),
        ("a-new", None, "device", "K1", "refreshed", "2026-12-17T00:00:00+00:00", "[]", 2, 0, 1),
        ("b-1", None, "device", "K2", "newer", "2026-12-10T00:00:00+00:00", "[]", 1, 1, 1),
    ]
    con.executemany("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    ordered = reports(path, limit=10)
    assert [r["subject"] for r in ordered] == ["K2", "K1"]
    assert ordered[1]["title"] == "refreshed"
