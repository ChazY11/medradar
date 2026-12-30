"""An event content correction must update entities_json too, never retain the old subject metadata."""
from __future__ import annotations

import json

from medradar.intelligence.events.schema import Event, Entity
from medradar.intelligence.events.store import EventStore


def _event(*, raw="Masimo", identifier=None, summary="初版摘要"):
    return Event(
        event_type="regulatory_approval", title="Masimo 获 510(k) 清关 K261022", summary=summary,
        event_date="2026-12-10", first_detected_at="2026-12-10T00:00:00+00:00",
        source_published_at="2026-12-10T00:00:00+00:00", last_verified_at="2026-12-10T00:00:00+00:00",
        confidence=0.8, importance=0.6,
        entities=(Entity(name="Masimo", role="subject", raw=raw, identifier=identifier),),
        evidence=(), extra={"k_number": "K261022"},
    )


def test_entity_metadata_correction_same_normalized_party_is_an_update_not_a_verification(tmp_path):
    first, corrected = _event(), _event(raw="Masimo Corporation", identifier="CIK0000937556")
    assert first.event_id == corrected.event_id, "normalized party identity stays the same"
    with EventStore(tmp_path / "events.db") as store:
        assert store.upsert(first, source_id="openfda_510k") == "inserted"
        assert store.upsert(corrected, source_id="openfda_510k") == "updated"
        row = store.connection.execute(
            "SELECT entities_json, first_detected_at, updated_at, last_verified_at FROM intel_event WHERE event_id=?",
            (first.event_id,)).fetchone()
        stored = json.loads(row["entities_json"])
        assert stored[0]["name"] == "Masimo"
        assert stored[0]["raw"] == "Masimo Corporation"
        assert stored[0]["identifier"] == "CIK0000937556"
        assert row["first_detected_at"] == "2026-12-10T00:00:00+00:00"
        verified_at = row["last_verified_at"]
        assert store.upsert(corrected, source_id="openfda_510k") == "verified"
        again = store.connection.execute(
            "SELECT entities_json, updated_at FROM intel_event WHERE event_id=?", (first.event_id,)).fetchone()
        assert json.loads(again["entities_json"]) == stored
        assert again["updated_at"] == row["updated_at"], "an identical third write must not move updated_at"
        assert again["updated_at"] >= verified_at


def test_summary_correction_also_writes_the_new_entities_payload(tmp_path):
    first = _event()
    changed = _event(raw="MASIMO", identifier="CIK0000937556", summary="上游更正后的摘要")
    assert first.event_id == changed.event_id
    with EventStore(tmp_path / "events.db") as store:
        store.upsert(first, source_id="openfda_510k")
        assert store.upsert(changed, source_id="openfda_510k") == "updated"
        row = store.connection.execute(
            "SELECT summary, entities_json FROM intel_event WHERE event_id=?", (first.event_id,)).fetchone()
        assert row["summary"] == "上游更正后的摘要"
        stored = json.loads(row["entities_json"])
        assert stored[0]["raw"] == "MASIMO" and stored[0]["identifier"] == "CIK0000937556"
