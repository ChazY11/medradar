"""Patent evidence carries its real publication date; repeated upsert fills old blanks."""
from __future__ import annotations

import json
import sqlite3

from medradar.intelligence.events import patents_events
from medradar.intelligence.events.schema import Entity, Event, Evidence
from medradar.intelligence.events.store import EventStore, _merge_json_list


def test_patent_evidence_uses_grant_date_as_its_own_published_at(tmp_path):
    ref = tmp_path / "reference.sqlite"
    con = sqlite3.connect(ref)
    con.executescript("""
      CREATE TABLE bulk_patent(patent_id TEXT, title TEXT, patent_date TEXT);
      CREATE TABLE bulk_patent_assignee(patent_id TEXT, organization TEXT, organization_norm TEXT, assignee_type TEXT);
    """)
    con.execute("INSERT INTO bulk_patent VALUES (?,?,?)", ("US1234567B2", "Steerable catheter", "2026-12-02"))
    con.execute("INSERT INTO bulk_patent_assignee VALUES (?,?,?,?)", ("US1234567B2", "Medtronic, Inc.", "MEDTRONIC INC", "applicant"))
    con.execute("INSERT INTO bulk_patent_assignee VALUES (?,?,?,?)", ("US1234567B2", "Medtronic, Inc.", "MEDTRONIC INC", "query_matched"))
    con.commit()
    con.close()
    events = patents_events.collect(ref, limit=10)
    assert len(events) == 1
    ev = events[0]
    assert ev.event_date == ev.source_published_at == "2026-12-02"
    assert ev.evidence[0].published_at == "2026-12-02"
    assert ev.evidence[0].url == "https://patents.google.com/patent/US1234567B2"
    assert ev.extra["date_basis"] == "patent_date"


def test_merge_evidence_fills_previously_unknown_fields_without_overwriting_known_ones():
    old = [{
        "url": "https://patents.google.com/patent/US1234567B2", "source_type": "patent_registry",
        "published_at": None, "quote": "original stored quote", "location": "bulk_patent+bulk_patent_assignee",
        "retrieved_at": "2026-12-06T00:00:00+00:00",
    }]
    incoming = {
        "url": "https://patents.google.com/patent/US1234567B2", "source_type": "patent_registry",
        "published_at": "2026-12-02", "quote": "changed wording should not replace stored quote",
        "location": "another locator", "retrieved_at": "2026-12-30T00:00:00+00:00",
    }
    merged_text = _merge_json_list(json.dumps(old), [incoming], key="url")
    merged = json.loads(merged_text)
    assert len(merged) == 1
    assert merged[0]["published_at"] == "2026-12-02"
    assert merged[0]["quote"] == "original stored quote"
    assert merged[0]["location"] == "bulk_patent+bulk_patent_assignee"
    assert merged[0]["retrieved_at"] == "2026-12-06T00:00:00+00:00"
    # Replaying the same richer evidence is byte-stable.
    assert _merge_json_list(merged_text, [incoming], key="url") == merged_text


def test_store_upsert_enriches_existing_patent_evidence_then_verifies(tmp_path):
    db = tmp_path / "radar.db"

    def patent_event(published_at):
        return Event(
            event_type="patent", title="Medtronic 获得专利授权 US1234567B2",
            summary="old stored event whose evidence lacked publication time",
            entities=[Entity(name="US1234567B2", role="patent", raw="US1234567B2"),
                      Entity(name="Medtronic", role="owner", raw="Medtronic")],
            evidence=[Evidence(
                url="https://patents.google.com/patent/US1234567B2", source_type="patent_registry",
                published_at=published_at, quote="US1234567B2 · Steerable catheter · applicant=Medtronic",
                location="bulk_patent+bulk_patent_assignee",
            )],
            event_date="2026-12-02", event_date_precision="day", source_published_at="2026-12-02",
            status="completed", confidence=0.85, importance=0.6, discovery_phase="backfill",
            extra={"patent_id": "US1234567B2"},
        )

    with EventStore(db) as store:
        assert store.upsert(patent_event(None), source_id="uspto_patents", allow_title_mismatch=True) == "inserted"
        old = json.loads(store.connection.execute("SELECT evidence_json FROM intel_event").fetchone()[0])
        assert old[0]["published_at"] is None
        assert store.upsert(patent_event("2026-12-02"), source_id="uspto_patents", allow_title_mismatch=True) == "updated"
        new = json.loads(store.connection.execute("SELECT evidence_json FROM intel_event").fetchone()[0])
        assert new[0]["published_at"] == "2026-12-02"
        assert new[0]["quote"] == old[0]["quote"]
        assert new[0]["retrieved_at"] == old[0]["retrieved_at"]
        assert store.upsert(patent_event("2026-12-02"), source_id="uspto_patents", allow_title_mismatch=True) == "verified"
