"""Current-snapshot lanes are backfill even when their source timestamp is recent.

Production read-only 2026-12-30: /ops reported live286 including6
usaspending_procurement snapshot awards;5 of those exceeded24h. The procurement
scanner explicitly declares every award backfill (current snapshot, FPDS
last_modified is a lower bound), but recompute_phases overwrote that policy and
promoted all6 into live. The truthful live count was280 with265 within24h
(94.64%), not286 with266 (93.01%).
"""
from __future__ import annotations

import sqlite3

from medradar.intelligence.events.store import EventStore
from medradar.intelligence.events.window import phase_for_event, phase_of_hours


def test_phase_policy_keeps_snapshot_lanes_backfill_regardless_of_recency():
    assert phase_for_event("usaspending_procurement", 2.0) == "backfill"
    assert phase_for_event("uspto_patents", 0.5) == "backfill"
    assert phase_for_event("openfda_recall", 2.0) == "live"
    assert phase_for_event("openfda_recall", 100.0) == "backfill"
    assert phase_of_hours(2.0) == "live" and phase_of_hours(100.0) == "backfill"


def _store_with_rows(tmp_path):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute("""CREATE TABLE intel_event(
        event_id TEXT PRIMARY KEY, source_id TEXT, source_published_at TEXT,
        first_detected_at TEXT, discovery_phase TEXT)""")
    rows = [
        ("proc2h", "usaspending_procurement", "2026-12-10T08:00:00+00:00", "2026-12-10T10:00:00+00:00", "live"),
        ("pat5h", "uspto_patents", "2026-12-10T08:00:00+00:00", "2026-12-10T13:00:00+00:00", "live"),
        ("recall2h", "openfda_recall", "2026-12-10T08:00:00+00:00", "2026-12-10T10:00:00+00:00", "live"),
        ("recall100h", "openfda_recall", "2026-12-05T08:00:00+00:00", "2026-12-09T12:00:00+00:00", "live"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?)", rows)
    con.commit()
    store = object.__new__(EventStore)
    store.connection = con
    return store


def test_recompute_and_store_latency_apply_the_same_policy(tmp_path):
    store = _store_with_rows(tmp_path)
    try:
        store.recompute_phases()
        phases = dict(store.connection.execute("SELECT event_id, discovery_phase FROM intel_event").fetchall())
        assert phases == {"proc2h": "backfill", "pat5h": "backfill", "recall2h": "live", "recall100h": "backfill"}
        assert store.latency_hours(phase="live") == [2.0]
        assert store.latency_hours(phase="backfill") == [2.0, 5.0, 100.0]
    finally:
        store.close()
