"""R26: identity is a filter, and a shared title is not a shared event.

Measured on production 2026-12-11, which is why these tests assert what they assert:

    identity buckets 1,467 · with >1 event 55 · spanning two sources 2 - and both of those were the same NIH
    grant ingested twice (sec_edgar and nih_reporter). The cross-source edge count today is zero real edges.

    titles that are not unique: 45 groups / 98 events. 24 of those groups sit inside sec_edgar alone, where
    "Company · 8-K item 2.02,9.01" is several different filings whose titles collide.

So: `identity=` must reach into every known key (a reader has a number, not a register), and the payload must say
when a title is shared, without pretending the rows are duplicates.
"""

from __future__ import annotations

import unittest

import pytest

try:  # pytest is optional for medradar selftest, and fastapi is an optional extra
    from fastapi.testclient import TestClient
except ModuleNotFoundError:  # pragma: no cover
    raise unittest.SkipTest("fastapi is not installed (optional 'product' extra)")

from medradar.radar.api import IDENTITY_KEYS, build_router
from medradar.radar.ledger import ObservationLedger
from medradar.radar.records import MappingResult, RawRecord


@pytest.fixture()
def client(tmp_path):
    from medradar.radar.api import RadarService

    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("openfda_510k", label="FDA", adapter_version="a1", cadence_hours=24)
    ledger.con.executescript(
        """
        CREATE TABLE IF NOT EXISTS intel_event (
            event_id TEXT PRIMARY KEY, event_type TEXT, status TEXT, title TEXT, summary TEXT,
            event_date TEXT, event_date_precision TEXT, first_detected_at TEXT, source_id TEXT,
            importance REAL, confidence REAL, evidence_json TEXT, extra_json TEXT
        );
        """
    )
    rows = [
        ("ev1", "regulatory_approval", "Acme · K261022 获批", "2026-12-10", "2026-12-10T01:00:00+00:00",
         '{"k_number": "K261022"}'),
        ("ev2", "safety_event", "Acme · 召回 同型号", "2026-12-10", "2026-12-10T02:00:00+00:00",
         '{"k_number": "K261022", "recall_number": "Z-0001-2027"}'),
        ("ev3", "corporate_change", "Acme · 8-K item 2.02,9.01", "2026-12-10", "2026-12-10T03:00:00+00:00",
         '{"accession": "0001-26-000001"}'),
        ("ev4", "corporate_change", "Acme · 8-K item 2.02,9.01", "2026-12-10", "2026-12-10T04:00:00+00:00",
         '{"accession": "0001-26-000002"}'),
    ]
    ledger.con.executemany(
        "INSERT INTO intel_event (event_id, event_type, title, event_date, first_detected_at, source_id,"
        " importance, confidence, evidence_json, extra_json) VALUES (?,?,?,?,?,'openfda_510k',0.5,0.9,'[]',?)",
        rows)
    ledger.con.commit()
    service = RadarService(str(tmp_path))  # the service takes a radar dir and resolves radar.db inside it
    return TestClient(build_router(service))


def test_identity_filters_across_every_key_not_just_the_one_you_typed(client):
    got = client.get("/api/radar/events", params={"identity": "K261022", "days": 3650, "limit": 20}).json()
    ids = sorted(item["event_id"] for item in got["items"])
    assert ids == ["ev1", "ev2"], "one number must find both the approval and the recall that name it"
    assert got["total"] == sum(got["by_type"].values()) == 2


def test_radar_window_compares_instants_and_keeps_the_two_clocks_separate(client, tmp_path):
    import sqlite3

    with sqlite3.connect(tmp_path / "radar.db") as db:
        db.execute("""UPDATE intel_event SET first_detected_at =
                      strftime('%Y-%m-%dT%H:%M:%SZ', 'now', '-24 hours', '-1 minute'),
                      event_date = NULL""")
        db.execute("""UPDATE intel_event SET first_detected_at = datetime('now','-2 hours'),
                      event_date = date('now','+30 days') WHERE event_id='ev2'""")
        db.execute("UPDATE intel_event SET event_date = date('now') WHERE event_id='ev3'")
        db.execute("UPDATE intel_event SET first_detected_at = datetime('now','+1 day') WHERE event_id='ev4'")
    for basis, expected in [('detected', 'ev2'), ('event', 'ev3')]:
        result = client.get("/api/radar/events", params={"days": 1, "basis": basis}).json()
        assert [i['event_id'] for i in result['items']] == [expected]
        assert result['total'] == result['count'] == 1


def test_identity_reaches_every_known_key(client):
    """A caller who has an accession should not have to say which register it belongs to."""
    got = client.get("/api/radar/events", params={"identity": "0001-26-000002", "days": 3650}).json()
    assert [item["event_id"] for item in got["items"]] == ["ev4"]
    assert {key for key, _kind in IDENTITY_KEYS} >= {"k_number", "accession", "recall_number"}


def test_a_shared_title_is_reported_as_a_collision_not_a_duplicate(client):
    got = client.get("/api/radar/events", params={"days": 3650, "limit": 20}).json()
    by_id = {item["event_id"]: item for item in got["items"]}
    assert by_id["ev3"]["title_collisions"] == 2
    assert by_id["ev1"]["title_collisions"] == 1
    # The two 8-K rows are different filings; the payload says "same title", not "same event".
    assert by_id["ev3"]["identity"]["value"] != by_id["ev4"]["identity"]["value"]
