"""SEARCH-UNIFICATION-001B #1: balanced candidates must not let bulk safety rows hide product news."""
from __future__ import annotations

import unittest

try:
    from fastapi.testclient import TestClient
    from medradar.radar.api import RadarService, build_router
    from medradar.radar.ledger import ObservationLedger
except ModuleNotFoundError:  # pragma: no cover
    raise unittest.SkipTest("fastapi is not installed (optional product extra)")

from medradar.radar.event_selection import group_of, select_balanced


def test_balanced_selection_keeps_minority_categories():
    items = [{"event_id": f"s{i}", "event_type": "safety_event", "importance": 0.9,
              "confidence": 0.9, "detected_at": "2026-12-20T10:00:00"} for i in range(120)]
    items.append({"event_id": "p1", "event_type": "product_launch", "importance": 0.8,
                  "confidence": 0.8, "detected_at": "2026-12-20T07:00:00"})
    items.append({"event_id": "pat1", "event_type": "patent", "importance": 0.5,
                  "confidence": 0.5, "detected_at": "2026-12-20T06:00:00"})
    got = select_balanced(items, 20)
    ids = {x["event_id"] for x in got}
    assert len(got) == 20
    assert "p1" in ids and "pat1" in ids
    assert any(x["event_type"] == "safety_event" for x in got)
    assert group_of("product_launch") == "product" and group_of("acquisition") == "corporate"
    # no safety-only monopoly and no fabricated bucket for an absent group
    assert group_of("clinical_trial_started") == "clinical"
    assert not any(group_of(x["event_type"]) == "regulatory" for x in got)


def _client(tmp_path):
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("openfda_maude", label="MAUDE", adapter_version="a1", cadence_hours=24)
    ledger.con.executescript("""
        CREATE TABLE IF NOT EXISTS intel_event (
            event_id TEXT PRIMARY KEY, event_type TEXT, status TEXT, title TEXT, summary TEXT,
            event_date TEXT, event_date_precision TEXT, first_detected_at TEXT, source_id TEXT,
            importance REAL, confidence REAL, evidence_json TEXT, extra_json TEXT,
            source_published_at TEXT
        );
    """)
    from datetime import datetime, timedelta, timezone
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    older = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for i in range(80):
        rows.append((f"safety-{i}", "safety_event", f"MAUDE safety row {i}", "2026-12-19", now, "openfda_maude", 0.6, 0.8))
    rows.append(("product-older", "product_launch", "Important device launch in window", "2026-12-19", older, "openfda_maude", 0.95, 0.9))
    for eid, etype, title, edate, detected, source, imp, conf in rows:
        ledger.con.execute(
            "INSERT INTO intel_event (event_id, event_type, title, event_date, first_detected_at,"
            " source_id, importance, confidence, evidence_json, extra_json, source_published_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, '[]', '{}', ?)",
            (eid, etype, title, edate, detected, source, imp, conf, detected))
    ledger.con.commit()
    return TestClient(build_router(RadarService(str(tmp_path))))


def test_events_api_returns_product_candidate_with_many_safety_rows(tmp_path):
    client = _client(tmp_path)
    body = client.get("/api/radar/events", params={"days": 1, "limit": 20, "basis": "detected"}).json()
    assert body["total"] == 81
    assert body["by_type"]["safety_event"] == 80 and body["by_type"]["product_launch"] == 1
    assert body["selection"] == "balanced" and body["count"] == 20
    ids = [x["event_id"] for x in body["items"]]
    assert "product-older" in ids
    assert ids[0] == "product-older"
    assert any(x["event_type"] == "safety_event" for x in body["items"])


if __name__ == "__main__":
    unittest.main()
