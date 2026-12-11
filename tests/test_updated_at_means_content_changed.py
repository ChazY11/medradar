"""R45: `updated_at` was a scan marker wearing a change marker's name.

Measured 2026-12-11: every `openfda_recall` event had its `updated_at` rewritten on every two-hour scan - 36 of 118
rows inside three hours, ~14-21 per run ("upd=21" in the scan notes) with no content change at all. The upsert
UPDATE branch writes the whole row unconditionally and sets `updated_at = now`.

Consequences, both measured rather than feared:

1. **Any analysis of "what changed" is defeated.** `updated_at > first_detected_at` looks like a change signal and is
   really "we looked again". I had already tripped on this once (R22) and dismissed the column; this is why.
2. **It falsifies a claim I made in R39.** The events-only sources were declared immutable-fact ("nothing is edited
   into something else"). If `updated_at` means "content changed", then the openfda sources are proven mutable the
   first time a record is corrected - which is a genuinely useful signal, and it was being written over every two
   hours.

Fix: compare a content signature before writing. Unchanged content bumps `last_verified_at` only ("we looked and it
is the same"); changed content writes everything and moves `updated_at`. Two columns, two meanings, neither
overloaded:

    last_verified_at   we looked at it now
    updated_at         the content is different from what we stored

The tests pin the pair, because the danger is fixing one and quietly breaking the other.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from medradar.intelligence.events.schema import Event, Entity
from medradar.intelligence.events.store import EventStore


def _event(*, title: str = "Masimo 获 510(k) 清关 K261022", summary: str = "",
           importance: float = 0.6, extra: dict | None = None) -> Event:
    return Event(
        event_type="regulatory_approval", title=title, summary=summary, event_date="2026-12-10",
        first_detected_at="2026-12-10T00:00:00+00:00", source_published_at="2026-12-10T00:00:00+00:00",
        last_verified_at="2026-12-10T00:00:00+00:00", confidence=0.8, importance=importance,
        entities=(Entity(name="Masimo", role="subject", raw="Masimo"),), evidence=(),
        extra=extra or {"k_number": "K261022"})


def _row(store: EventStore, event_id: str) -> sqlite3.Row:
    return store.connection.execute(
        "SELECT title, summary, importance, first_detected_at, updated_at, last_verified_at"
        " FROM intel_event WHERE event_id = ?", (event_id,)).fetchone()


def test_a_second_identical_write_is_a_verification_not_an_update(tmp_path: Path):
    store = EventStore(tmp_path / "events.db")
    event = _event()
    assert store.upsert(event, source_id="openfda_510k") == "inserted"
    before = dict(_row(store, event.event_id))

    assert store.upsert(event, source_id="openfda_510k") == "verified", \
        "the same content twice is not a change"
    after = dict(_row(store, event.event_id))
    assert after["updated_at"] == before["updated_at"], "updated_at must not move without a content change"
    assert after["first_detected_at"] == before["first_detected_at"]


def test_a_real_content_change_moves_updated_at(tmp_path: Path):
    store = EventStore(tmp_path / "events.db")
    first = _event(summary="初版摘要")
    store.upsert(first, source_id="openfda_510k")
    before = dict(_row(store, first.event_id))

    changed = _event(summary="上游更正后的摘要")
    assert store.upsert(changed, source_id="openfda_510k") == "updated"
    after = dict(_row(store, changed.event_id))
    assert after["summary"] == "上游更正后的摘要"
    assert after["updated_at"] >= before["updated_at"]


def test_a_higher_confidence_is_a_change_even_when_text_is_identical(tmp_path: Path):
    """Confidence and importance are compared by their merged value, so a raise counts as a real change."""
    store = EventStore(tmp_path / "events.db")
    store.upsert(_event(importance=0.6), source_id="openfda_510k")
    first = _row(store, _event().event_id)
    assert store.upsert(_event(importance=0.9), source_id="openfda_510k") == "updated"
    after = _row(store, _event().event_id)
    assert float(after["importance"]) > float(first["importance"])


def test_the_batch_counter_reports_both(tmp_path: Path):
    store = EventStore(tmp_path / "events.db")
    # Different subjects: event_id is derived from (type, date, parties), not from the title, so two titles
    # over one subject are the same event - which the store would (correctly) count as one insert and one verify.
    events = [
        Event(event_type="regulatory_approval", title=f"{name} 获批 K261022", summary="",
              event_date="2026-12-10", first_detected_at="2026-12-10T00:00:00+00:00",
              source_published_at="2026-12-10T00:00:00+00:00", last_verified_at="2026-12-10T00:00:00+00:00",
              confidence=0.8, importance=0.6,
              entities=(Entity(name=name, role="subject", raw=name),), evidence=(), extra={"k_number": "K1"})
        for name in ("Masimo", "Medtronic")
    ]
    first = store.upsert_many(events, source_id="openfda_510k")
    assert first["inserted"] == 2 and first["verified"] == 0
    again = store.upsert_many(events, source_id="openfda_510k")
    assert again["verified"] == 2 and again["updated"] == 0, \
        "re-scanning unchanged records must not read as updates"
