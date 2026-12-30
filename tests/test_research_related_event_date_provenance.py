"""Related safety events must not say 日期不明 when a labelled publication/first-seen date is stored."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import _event_when_label, event_research


def _fixtures(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT,"
                " status TEXT, event_date TEXT, source_published_at TEXT, first_detected_at TEXT,"
                " importance REAL, confidence REAL, source_id TEXT, entities_json TEXT, evidence_json TEXT,"
                " extra_json TEXT, updated_at TEXT)")
    entities = json.dumps([{"name": "Acme Medical", "role": "manufacturer"}])
    rows = [
        ("ev_current", "safety_event", "Acme Medical recall current", "", "announced", None,
         "2026-12-08T16:05:59+00:00", "2026-12-12T05:08:22+00:00", 0.6, 0.8, "mhra_fsn", entities, "[]", "{}", None),
        ("ev_other_pub", "safety_event", "Acme Medical recall published-date only", "", "announced", None,
         "2026-12-05T08:00:00+00:00", "2026-12-12T05:08:22+00:00", 0.6, 0.8, "bfarm_fsn", entities, "[]", "{}", None),
        ("ev_other_event", "safety_event", "Acme Medical recall true event date", "", "announced", "2026-11-30",
         "2026-12-02T08:00:00+00:00", "2026-12-12T05:08:22+00:00", 0.6, 0.8, "bfarm_fsn", entities, "[]", "{}", None),
        ("ev_other_first", "safety_event", "Acme Medical recall first-seen fallback", "", "announced", None, None,
         "2026-12-01T03:04:05+00:00", 0.6, 0.8, "manual", entities, "[]", "{}", None),
        ("ev_other_unknown", "safety_event", "Acme Medical recall no dates", "", "announced", None, None, None,
         0.6, 0.8, "manual", entities, "[]", "{}", None),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    ref = tmp_path / "reference.db"
    refcon = sqlite3.connect(ref)
    refcon.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE paper_device_link(brand TEXT, company TEXT, paper_id TEXT, pmid TEXT, title TEXT, year TEXT,
        match_level TEXT, source TEXT, query TEXT, fetched_at TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT);
    """)
    refcon.commit()
    refcon.close()
    return radar, ref


def test_publication_date_is_shown_with_its_own_label_not_promoted_to_event_date():
    assert _event_when_label(None, "2026-12-05T08:00:00+00:00", "2026-12-12T05:08:22+00:00") == "发布于 2026-12-05"
    assert _event_when_label("2026-11-30", "2026-12-02T08:00:00+00:00", None) == "2026-11-30"
    assert _event_when_label(None, None, "2026-12-01T03:04:05+00:00") == "首次发现 2026-12-01"
    assert _event_when_label(None, None, None) == "日期不明"


def test_related_safety_uses_stored_publication_date_and_preserves_unknown_only_when_all_absent(tmp_path):
    radar, ref = _fixtures(tmp_path)
    record = event_research(radar, ref, "ev_current")
    safety = {section.section_id: section for section in record.sections}["related_safety"]
    facts = safety.facts
    assert facts[0].startswith("本条事件本身即安全事件：发布于 2026-12-08 ·")
    joined = "\n".join(facts)
    assert "发布于 2026-12-05 · Acme Medical recall published-date only" in joined
    assert "2026-11-30 · Acme Medical recall true event date" in joined
    assert "发布于 2026-11-30" not in joined
    assert "首次发现 2026-12-01 · Acme Medical recall first-seen fallback" in joined
    assert "日期不明 · Acme Medical recall no dates" in joined
    assert "日期不明 · Acme Medical recall published-date only" not in joined
    assert "日期不明 · Acme Medical recall current" not in joined
