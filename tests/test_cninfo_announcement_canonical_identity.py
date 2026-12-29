"""CNINFO official announcement ids must survive event-id scheme changes."""
from __future__ import annotations

import json
import sqlite3

from medradar.intelligence.events.dedupe import apply_plan, plan
from medradar.intelligence.events.schema import canonical_event_id


def test_canonical_event_id_uses_the_official_cninfo_announcement_id():
    a = canonical_event_id({"announcement_id": "1225734856", "window_days": 14})
    b = canonical_event_id({"announcement_id": " 1225734856 ", "sec_code": "300328"})
    assert a and a == b and a.startswith("cev_")
    assert canonical_event_id({"announcement_id": "1225734857"}) != a
    assert canonical_event_id({"announcement_id": ""}) == ""


def test_legacy_cninfo_duplicate_without_stored_canonical_key_is_repairable(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.executescript("""
      CREATE TABLE intel_event(
        event_id TEXT PRIMARY KEY, source_id TEXT, title TEXT,
        first_detected_at TEXT, last_verified_at TEXT, confidence REAL, importance REAL,
        extra_json TEXT, evidence_json TEXT, canonical_event_id TEXT, content_signature TEXT
      );
      CREATE TABLE research_task(task_id TEXT PRIMARY KEY, dedupe_key TEXT UNIQUE, subject TEXT, updated_at TEXT);
      CREATE TABLE research_report(report_id TEXT PRIMARY KEY, task_id TEXT, subject TEXT);
    """)
    extra = json.dumps({"announcement_id": "1225734856", "sec_code": "300328"})
    rows = [
        ("ev_legacy", "2026-12-18T12:13:34+00:00", [{"url": "http://static.cninfo.com.cn/one.pdf"}]),
        ("ev_new_id_scheme", "2026-12-19T06:14:06+00:00", [{"url": "http://static.cninfo.com.cn/one.pdf"}]),
    ]
    for event_id, first, evidence in rows:
        con.execute(
            "INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (event_id, "cninfo_announcements", "宜安科技：获得医疗器械生产许可证的公告",
             first, first, 0.9, 0.55, extra, json.dumps(evidence, ensure_ascii=False), None, "old-signature"),
        )
    con.commit()

    # Both legacy rows still have NULL canonical_event_id. The planner derives the key
    # from extra_json, so adding announcement_id to the canonical identity is enough
    # to recognize the pair as same-source/same-title safe repair candidates.
    pdata = plan(con)
    key = canonical_event_id({"announcement_id": "1225734856"})
    assert pdata["safe_groups"] == 1 and pdata["safe_excess_rows"] == 1
    assert pdata["manual_review_groups"] == []
    assert con.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0] == 2

    result = apply_plan(con, plan_data=pdata, backup_path=tmp_path / "before-cninfo-merge.sqlite")
    assert result["merged_groups"] == 1 and result["deleted_excess_events"] == 1
    survivor = con.execute(
        "SELECT event_id, canonical_event_id, first_detected_at, content_signature FROM intel_event"
    ).fetchone()
    assert tuple(survivor) == ("ev_legacy", key, "2026-12-18T12:13:34+00:00", None)
    assert con.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0] == 1
    con.close()
