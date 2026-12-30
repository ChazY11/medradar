"""schema.dedupe keeps every distinct proof once, not every duplicate copy.

Measured on production read-only 2026-12-31: 16 intel_event rows carried 20
identical extra Evidence objects (10 SEC acquisition rows, 6 openFDA PMA rows).
The old merge extended the evidence list blindly and did not normalize a lone
event either. Identity here is (url, location, quote); retrieval timestamps do
not make an otherwise identical copy a new proof.
"""
from __future__ import annotations

import json

from medradar.intelligence.events.schema import Event, Entity, Evidence, dedupe
from medradar.intelligence.events.store import EventStore

URL = "https://api.fda.gov/device/pma.json?search=pma_number:P999999"
QUOTE_A = "pma_number=P999999 decision_date=2026-12-02 decision_code=APPR"
QUOTE_B = "pma_number=P999999 decision_date=2026-12-02 device_name=Example"


def _evidence(url=URL, location="openFDA device/pma", quote=QUOTE_A, retrieved="2026-12-02T00:00:00+00:00"):
    return Evidence(
        url=url,
        source_type="regulator",
        published_at="2026-12-02",
        retrieved_at=retrieved,
        location=location,
        quote=quote,
    )


def _event(*evidence, confidence=0.8, title="Example Devices Inc. 获 PMA 批准 P999999", first="2026-12-02T01:00:00+00:00"):
    return Event(
        event_type="regulatory_approval",
        title=title,
        summary="invented approval fixture",
        entities=[Entity(name="Example Devices Inc.", role="subject")],
        evidence=list(evidence),
        event_date="2026-12-02",
        status="announced",
        confidence=confidence,
        importance=0.5,
        first_detected_at=first,
        extra={"pma_number": "P999999"},
    )


def test_same_proof_from_two_duplicate_events_is_stored_once():
    first = _event(_evidence())
    second_copy = _evidence(retrieved="2026-12-02T02:00:00+00:00")
    second = _event(second_copy, confidence=0.7, title="fallback title", first="2026-12-02T04:00:00+00:00")

    merged = dedupe([first, second])

    assert len(merged) == 1
    assert merged[0].title == "Example Devices Inc. 获 PMA 批准 P999999"
    assert len(merged[0].evidence) == 1
    assert merged[0].evidence[0] is first.evidence[0]
    assert merged[0].first_detected_at == "2026-12-02T01:00:00+00:00"


def test_a_lone_event_with_repeated_evidence_is_normalized():
    proof = _evidence()
    event = _event(proof, _evidence(retrieved="2026-12-02T02:00:00+00:00"), _evidence())

    merged = dedupe([event])

    assert len(merged) == 1
    assert len(merged[0].evidence) == 1
    assert merged[0].evidence[0] is proof


def test_same_url_with_distinct_locations_or_quotes_keeps_each_proof():
    first = _evidence(location="paragraph 1", quote=QUOTE_A)
    second = _evidence(location="paragraph 2", quote=QUOTE_A)
    third = _evidence(location="paragraph 1", quote=QUOTE_B)

    merged = dedupe([_event(first, second), _event(third)])

    assert len(merged) == 1
    assert merged[0].evidence == [first, second, third]


def test_same_quote_from_two_source_urls_keeps_each_source():
    first = _evidence(url="https://example.invalid/pma/P999999")
    second = _evidence(url="https://example.invalid/pma/supplement/P999999-S001")

    merged = dedupe([_event(first), _event(second)])

    assert len(merged) == 1
    assert merged[0].evidence == [first, second]


def test_higher_confidence_representative_keeps_union_and_earliest_detection():
    proof_a = _evidence()
    proof_b = _evidence(location="paragraph 2", quote=QUOTE_B)
    first = _event(proof_a, confidence=0.7, title="lower-confidence title", first="2026-12-02T03:00:00+00:00")
    second = _event(proof_b, proof_a, confidence=0.9, title="higher-confidence title", first="2026-12-02T01:00:00+00:00")

    merged = dedupe([first, second])

    assert len(merged) == 1
    assert merged[0].title == "higher-confidence title"
    assert merged[0].confidence == 0.9
    assert merged[0].evidence == [proof_a, proof_b]
    assert merged[0].first_detected_at == "2026-12-02T01:00:00+00:00"


def test_distinct_event_identities_stay_separate_and_each_is_normalized():
    proof = _evidence()
    a = _event(proof, _evidence())
    b = _event(_evidence(), title="Other invented subject")
    b.extra["pma_number"] = "P888888"
    b.entities = [Entity(name="Another Example Inc.", role="subject")]

    merged = dedupe([a, b])

    assert len(merged) == 2
    assert {event.event_id for event in merged} == {a.event_id, b.event_id}
    assert all(len(event.evidence) == 1 for event in merged)


def test_store_receives_one_evidence_item_after_dedupe(tmp_path):
    first = _event(_evidence())
    second = _event(_evidence(retrieved="2026-12-02T02:00:00+00:00"), confidence=0.7)
    with EventStore(tmp_path / "events.db") as store:
        counts = store.upsert_many(dedupe([first, second]), source_id="openfda_pma")
        assert counts == {"inserted": 1, "updated": 0, "verified": 0, "refused": 0}
        row = store.connection.execute("SELECT title, evidence_json FROM intel_event").fetchone()
        assert row["title"] == "Example Devices Inc. 获 PMA 批准 P999999"
        assert len(json.loads(row["evidence_json"])) == 1
