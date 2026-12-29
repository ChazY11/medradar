"""Patent evidence carries its real publication date; repeated upsert fills old blanks."""
from __future__ import annotations

import json
import sqlite3

from medradar.intelligence.events import patents_events, procurement, regulatory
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


def test_merge_evidence_can_replace_or_clear_authoritative_published_at_only():
    url = "https://api.fda.gov/device/event.json?search=mdr_report_key:50086458"
    old = [{
        "url": url, "source_type": "openfda_maude", "published_at": "20261005",
        "quote": "stored quote", "location": "stored location",
        "retrieved_at": "2026-12-06T00:00:00+00:00",
    }]
    corrected = {
        "url": url, "source_type": "openfda_maude", "published_at": "2026-10-05",
        "quote": "different wording", "location": "different location",
        "retrieved_at": "2026-12-30T00:00:00+00:00",
    }
    old_text = json.dumps(old)
    # Default fill-only behavior keeps an existing non-empty value.
    assert json.loads(_merge_json_list(old_text, [corrected], key="url"))[0]["published_at"] == "20261005"
    replaced = json.loads(_merge_json_list(
        old_text, [corrected], key="url", replace_fields=("published_at",)
    ))
    assert replaced == [{
        "url": url, "source_type": "openfda_maude", "published_at": "2026-10-05",
        "quote": "stored quote", "location": "stored location",
        "retrieved_at": "2026-12-06T00:00:00+00:00",
    }]
    cleared = json.loads(_merge_json_list(
        old_text, [{**corrected, "published_at": None}], key="url", replace_fields=("published_at",)
    ))
    assert cleared[0]["published_at"] is None
    assert cleared[0]["quote"] == "stored quote" and cleared[0]["location"] == "stored location"


def test_maude_evidence_uses_the_same_iso_receipt_date_as_the_event():
    rows = [{
        "mdr_report_key": "50086458", "date_received": "20261005", "event_type": "Injury",
        "device": [{"manufacturer_d_name": "Medtronic"}],
    }]
    event = regulatory._events_from_maude(rows, window=60)[0]
    assert event.event_date == event.source_published_at == event.evidence[0].published_at == "2026-10-05"
    assert event.evidence[0].quote == "mdr_report_key=50086458 date_received=20261005"


def test_procurement_evidence_uses_fpds_modified_time_and_not_snapshot_available_time(tmp_path):
    db = tmp_path / "warehouse.sqlite"
    con = sqlite3.connect(db)
    con.execute("""CREATE TABLE procurement_awards(
        procurement_id TEXT, buyer TEXT, buyer_subagency TEXT, supplier TEXT, company_key TEXT,
        product_category TEXT, contract_value REAL, period_start TEXT, period_end TEXT,
        source_url TEXT, available_at TEXT, matched_alias INTEGER, payload TEXT)""")
    rows = [
        ("AWARD-1", "Department of Veterans Affairs", "VHA", "Medtronic", "medtronic",
         "Electromedical apparatus", 22544138.0, "2024-04-01", "2024-09-30",
         "https://example.test/awards/AWARD-1", "2026-12-08T12:18:34Z", 1,
         json.dumps({"last_modified_date": "2026-10-20 07:51:41"})),
        ("AWARD-2", "Department of Veterans Affairs", "VHA", "Medtronic", "medtronic",
         "Electromedical apparatus", 1000.0, "2024-05-01", "2024-09-30",
         "https://example.test/awards/AWARD-2", "2026-12-08T12:18:34Z", 1, "{}"),
    ]
    con.executemany("INSERT INTO procurement_awards VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()
    events = procurement.collect(db, limit=10)
    assert len(events) == 2
    bounded, unknown = events
    assert bounded.source_published_at == bounded.evidence[0].published_at == "2026-10-20T07:51:41Z"
    assert bounded.evidence[0].published_at != "2026-12-08T12:18:34Z"
    assert bounded.extra["latency_basis"] == "lower_bound_from_fpds_last_modified"
    assert unknown.source_published_at is None and unknown.evidence[0].published_at is None
    assert unknown.extra["latency_basis"] is None


def test_store_upsert_replaces_compact_maude_evidence_timestamp_and_preserves_other_fields(tmp_path):
    db = tmp_path / "radar.db"
    url = "https://api.fda.gov/device/event.json?search=mdr_report_key:50086458"

    def event(published, *, quote="stored quote", location="stored location",
              retrieved="2026-12-06T00:00:00+00:00"):
        return Event(
            event_type="safety_event", title="Medtronic MDR 50086458（Injury）",
            summary="FDA MAUDE 不良事件报告", entities=[Entity(name="Medtronic", role="manufacturer", raw="Medtronic")],
            evidence=[Evidence(url=url, source_type="openfda_maude", published_at=published,
                               quote=quote, location=location, retrieved_at=retrieved)],
            event_date="2026-10-05", event_date_precision="day", source_published_at="2026-10-05",
            status="completed", confidence=0.85, importance=0.60, discovery_phase="backfill",
            extra={"mdr_report_key": "50086458"},
        )

    with EventStore(db) as store:
        assert store.upsert(event("20261005"), source_id="openfda_maude", allow_title_mismatch=True) == "inserted"
        old = json.loads(store.connection.execute("SELECT evidence_json FROM intel_event").fetchone()[0])
        assert old[0]["published_at"] == "20261005"
        assert store.upsert(event("2026-10-05", quote="changed wording", location="changed location",
                                  retrieved="2026-12-30T00:00:00+00:00"),
                            source_id="openfda_maude", allow_title_mismatch=True) == "updated"
        new = json.loads(store.connection.execute("SELECT evidence_json FROM intel_event").fetchone()[0])
        assert new[0]["published_at"] == "2026-10-05"
        assert new[0]["quote"] == "stored quote" and new[0]["location"] == "stored location"
        assert new[0]["retrieved_at"] == "2026-12-06T00:00:00+00:00"
        assert store.upsert(event("2026-10-05"), source_id="openfda_maude",
                            allow_title_mismatch=True) == "verified"


def test_store_upsert_can_clear_old_snapshot_time_when_fpds_modified_is_absent(tmp_path):
    db = tmp_path / "radar.db"
    url = "https://example.test/awards/AWARD-2"

    def event(published):
        return Event(
            event_type="procurement_award", title="Medtronic 获得采购合同",
            summary="采购合同", entities=[Entity(name="Medtronic", role="supplier", raw="Medtronic")],
            evidence=[Evidence(url=url, source_type="usaspending", published_at=published,
                               quote="stored procurement quote", location="spending_by_award")],
            event_date="2024-05-01", event_date_precision="day", source_published_at=published,
            status="completed", confidence=0.85, importance=0.60, discovery_phase="backfill",
            extra={"procurement_id": "AWARD-2"},
        )

    with EventStore(db) as store:
        assert store.upsert(event("2026-12-08T12:18:34Z"), source_id="usaspending_procurement",
                            allow_title_mismatch=True) == "inserted"
        assert store.upsert(event(None), source_id="usaspending_procurement",
                            allow_title_mismatch=True) == "updated"
        stored = json.loads(store.connection.execute("SELECT evidence_json FROM intel_event").fetchone()[0])
        assert stored[0]["published_at"] is None
        assert stored[0]["quote"] == "stored procurement quote"
        assert store.upsert(event(None), source_id="usaspending_procurement",
                            allow_title_mismatch=True) == "verified"
