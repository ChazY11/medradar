"""R46: coverage of `last_verified_at` - and the backwards case it exposed.

Measured 2026-12-11: 442 events written in the previous three days had `last_verified_at IS NULL`. The freshest
records were therefore invisible to any "verified recently" measure - the reverse of what the column is for. Cause:
the adapters leave the field empty and the INSERT wrote it straight through, while only the UPDATE path stamped
`now`.

The fix is one line with a reason: a newly discovered event has just been verified (that is what discovering it
means), so insert-time verification falls back to `now`.

These tests pin the writer, because the failure mode is silent: nothing errors, a coverage number just reads low in a
way that looks like the scanners are idle.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.intelligence.events.schema import Event, Entity
from medradar.intelligence.events.store import EventStore


def _event(*, name: str = "Masimo", verified: str | None = None) -> Event:
    return Event(
        event_type="regulatory_approval", title=f"{name} 获批 K261022", summary="", event_date="2026-12-10",
        first_detected_at="2026-12-10T00:00:00+00:00", source_published_at="2026-12-10T00:00:00+00:00",
        last_verified_at=verified, confidence=0.8, importance=0.6,
        entities=(Entity(name=name, role="subject", raw=name),), evidence=(), extra={"k_number": "K1"})


def _row(store: EventStore, event_id: str) -> sqlite3.Row:
    return store.connection.execute(
        "SELECT first_detected_at, last_verified_at FROM intel_event WHERE event_id = ?", (event_id,)).fetchone()


def test_a_new_event_is_verified_at_insert_time(tmp_path: Path):
    """The adapter leaves the field empty; a discovered event has still just been verified."""
    store = EventStore(tmp_path / "events.db")
    event = _event()
    assert store.upsert(event, source_id="openfda_510k") == "inserted"
    row = _row(store, event.event_id)
    assert row["last_verified_at"] is not None, "a freshly discovered event cannot be unverified"
    assert row["last_verified_at"] >= row["first_detected_at"]


def test_an_explicit_verification_time_is_not_overwritten(tmp_path: Path):
    store = EventStore(tmp_path / "events.db")
    event = _event(verified="2026-12-10T06:00:00+00:00")
    store.upsert(event, source_id="openfda_510k")
    assert _row(store, event.event_id)["last_verified_at"] == "2026-12-10T06:00:00+00:00"


def test_no_event_is_written_without_a_verification_time(tmp_path: Path):
    store = EventStore(tmp_path / "events.db")
    for name in ("Masimo", "Medtronic", "Abbott"):
        store.upsert(_event(name=name), source_id="openfda_510k")
    missing = store.connection.execute(
        "SELECT COUNT(*) FROM intel_event WHERE last_verified_at IS NULL").fetchone()[0]
    assert missing == 0
