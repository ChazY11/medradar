"""SHOWCASE-001 #1332: homepage/API event feed excludes off-topic generic newswire rows."""
from __future__ import annotations

import unittest

try:  # fastapi is optional in the offline suite
    from fastapi.testclient import TestClient
    from medradar.radar.api import RadarService, build_router
    from medradar.radar.ledger import ObservationLedger
except ModuleNotFoundError:  # pragma: no cover
    raise unittest.SkipTest("fastapi is not installed (optional product extra)")


def _client(tmp_path):
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("news_prnews_health", label="PRNewswire Health", adapter_version="a1", cadence_hours=24)
    ledger.con.executescript("""
        CREATE TABLE IF NOT EXISTS intel_event (
            event_id TEXT PRIMARY KEY, event_type TEXT, status TEXT, title TEXT, summary TEXT,
            event_date TEXT, event_date_precision TEXT, first_detected_at TEXT, source_id TEXT,
            importance REAL, confidence REAL, evidence_json TEXT, extra_json TEXT,
            source_published_at TEXT
        );
    """)
    for eid, title in (
        ("core", "Medtronic launches a catheter with new sensor"),
        ("noise", "EVS Launches AssureFaceMatch to Help Prevent Account Takeover Through Biometric Authentication"),
    ):
        ledger.con.execute(
            "INSERT INTO intel_event (event_id, event_type, title, event_date, first_detected_at, source_id,"
            " importance, confidence, evidence_json, extra_json, source_published_at)"
            " VALUES (?, 'product_launch', ?, datetime('now'), datetime('now'), 'news_prnews_health',"
            " 0.5, 0.8, '[]', '{}', datetime('now'))", (eid, title))
    ledger.con.commit()
    return TestClient(build_router(RadarService(str(tmp_path))))


def test_events_default_excludes_off_topic_and_counts_match(tmp_path):
    client = _client(tmp_path)
    got = client.get("/api/radar/events", params={"days": 1, "limit": 20}).json()
    assert got["count"] == 1 and got["total"] == 1
    assert got["by_type"] == {"product_launch": 1}
    assert [item["title"] for item in got["items"]] == ["Medtronic launches a catheter with new sensor"]
    assert all(item["focus"] != "off_topic" for item in got["items"])


def test_events_include_off_topic_flag_keeps_diagnostics(tmp_path):
    client = _client(tmp_path)
    got = client.get("/api/radar/events", params={"days": 1, "limit": 20, "include_off_topic": "true"}).json()
    assert got["total"] == 2 and got["count"] == 2
    assert {item["focus"] for item in got["items"]} == {"core", "off_topic"}
