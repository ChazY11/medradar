"""NIH official project numbers must survive event-id scheme changes."""
from __future__ import annotations

import json
import sqlite3

from medradar.intelligence.events.dedupe import apply_plan, plan
from medradar.intelligence.events.schema import canonical_event_id


def test_canonical_event_id_uses_the_official_nih_project_number():
    a = canonical_event_id({"project_num": "5R01MH132746-03", "agency": "NIMH"})
    b = canonical_event_id({"project_num": " 5r01mh132746-03 ", "fiscal_year": 2026})
    assert a and a == b and a.startswith("cev_")
    assert canonical_event_id({"project_num": "5R01MH132746-04"}) != a
    assert canonical_event_id({"project_num": ""}) == ""


def _fixture(tmp_path):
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
    return con


def _insert(con, event_id, source_id, title, first, extra, url):
    con.execute(
        "INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        (event_id, source_id, title, first, first, 0.9, 0.55,
         json.dumps(extra, ensure_ascii=False), json.dumps([{"url": url}]), None, "old-signature"),
    )


def test_legacy_nih_duplicate_without_stored_canonical_key_is_repairable(tmp_path):
    con = _fixture(tmp_path)
    title = "DUKE UNIVERSITY 获 NINDS 资助 · Treating Central Post-Stroke Pain"
    project = {"project_num": "1UG3NS150067-01", "agency": "NINDS"}
    _insert(con, "ev_legacy_nih", "nih_reporter", title,
            "2026-12-06T16:03:27+00:00", project, "https://reporter.nih.gov/project-details/one")
    _insert(con, "ev_new_id_scheme", "nih_reporter", title,
            "2026-12-19T20:15:44+00:00", project, "https://reporter.nih.gov/project-details/one")
    con.commit()

    pdata = plan(con)
    key = canonical_event_id({"project_num": "1UG3NS150067-01"})
    assert pdata["safe_groups"] == 1 and pdata["safe_excess_rows"] == 1
    assert pdata["manual_review_groups"] == []

    result = apply_plan(con, plan_data=pdata, backup_path=tmp_path / "before-nih-merge.sqlite")
    assert result["merged_groups"] == 1 and result["deleted_excess_events"] == 1
    survivor = con.execute(
        "SELECT event_id, source_id, canonical_event_id, first_detected_at FROM intel_event"
    ).fetchone()
    assert tuple(survivor) == ("ev_legacy_nih", "nih_reporter", key, "2026-12-06T16:03:27+00:00")
    con.close()


def test_misrouted_cross_source_project_stays_for_manual_review(tmp_path):
    con = _fixture(tmp_path)
    title = "UNIVERSITY OF PITTSBURGH 获 NIDA 资助 · Modulating pain"
    project = {"project_num": "4UH3DA060431-03", "agency": "NIDA"}
    _insert(con, "ev_nih", "nih_reporter", title,
            "2026-12-06T16:03:27+00:00", project, "https://reporter.nih.gov/project-details/a")
    _insert(con, "ev_wrong_source", "sec_edgar", title,
            "2026-12-06T16:03:28+00:00", project, "https://reporter.nih.gov/project-details/b")
    con.commit()

    pdata = plan(con)
    assert pdata["safe_groups"] == 0
    assert len(pdata["manual_review_groups"]) == 1
    review = pdata["manual_review_groups"][0]
    assert review["sources"] == ["nih_reporter", "sec_edgar"]
    assert sorted(review["event_ids"]) == ["ev_nih", "ev_wrong_source"]
    con.close()
