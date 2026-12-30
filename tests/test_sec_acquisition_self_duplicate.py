"""A first-person completed acquisition must be emitted once, with its specific title.

Measured on the 68-row SEC acquisition snapshot after PR #2380: ten rows contained
``the Company completed the acquisition of ...``.  The filer rule emitted the
specific ``完成收购`` event and the third-party fallback normalized ``the Company``
back to the same filer, then emitted a second ``收购`` object with the same
computed event_id.  A direct EventStore consumer processed both: it inserted one
row, then replaced its title with the generic fallback on the second write.
The production scanner calls schema.dedupe() first, which keeps the specific
title but still appends the identical Evidence object a second time.

All names below are invented; no company-specific matching is introduced.
"""
from __future__ import annotations

from medradar.intelligence.events.extract import extract_acquisitions
from medradar.intelligence.events.schema import dedupe
from medradar.intelligence.events.store import EventStore

URL = "https://example.invalid/filing.htm"
ACQUIRER = "Example Holdings Inc."


def _extract(text: str):
    return extract_acquisitions(
        text, acquirer_name=ACQUIRER, source_url=URL, source_type="sec_10q"
    )


def test_company_completed_acquisition_emits_one_specific_event():
    hits = _extract(
        "On December 26, 2025, the Company completed the acquisition of "
        "Northwind Biotech, a private company."
    )
    assert len(hits) == 1
    event = hits[0]
    assert event.title == f"{ACQUIRER} 完成收购 Northwind Biotech"
    assert event.status == "completed"
    assert event.confidence == 0.8
    assert event.event_date == "2025-12-26"
    assert [(party.role, party.name) for party in event.entities] == [
        ("acquirer", ACQUIRER),
        ("target", "Northwind Biotech"),
    ]


def test_filer_resolved_third_party_fallback_is_still_kept_when_no_specific_rule_matches():
    """``the Company acquired ...`` has no filer-specific match and must survive."""
    hits = _extract(
        "On May 31, 2024, the Company acquired all of the outstanding shares of "
        "Pinecrest Devices Inc."
    )
    assert len(hits) == 1
    event = hits[0]
    assert event.title == f"{ACQUIRER} 收购 Pinecrest Devices Inc"
    assert event.status == "completed"
    assert event.entities[0].name == ACQUIRER
    assert event.entities[1].name == "Pinecrest Devices Inc"


def test_distinct_events_in_one_paragraph_are_both_preserved():
    hits = _extract(
        "On January 2, 2026, the Company completed the acquisition of Northwind Instruments. "
        "On February 3, 2026, the Company completed the acquisition of Lantern Medical."
    )
    assert [(event.event_id, event.event_date, event.title) for event in hits] == [
        (
            "ev_66f5fc30e2d88a9f5d581a61",
            "2026-01-02",
            f"{ACQUIRER} 完成收购 Northwind Instruments",
        ),
        (
            "ev_75c153179fe53b8aa1c8b822",
            "2026-02-03",
            f"{ACQUIRER} 完成收购 Lantern Medical",
        ),
    ]
    assert len({event.event_id for event in hits}) == 2


def test_one_sentence_is_one_store_write_and_keeps_the_specific_title(tmp_path):
    hits = _extract(
        "On July 29, 2026, the Company completed the acquisition of "
        "Firefly Bio, a privately held biotechnology company."
    )
    assert len(hits) == 1
    with EventStore(tmp_path / "events.db") as store:
        counts = store.upsert_many(hits, source_id="sec_edgar")
        assert counts == {"inserted": 1, "updated": 0, "verified": 0, "refused": 0}
        rows = store.connection.execute(
            "SELECT event_id, title, status FROM intel_event"
        ).fetchall()
        assert len(rows) == 1
        assert rows[0]["event_id"] == hits[0].event_id
        assert rows[0]["title"] == f"{ACQUIRER} 完成收购 Firefly Bio"
        assert rows[0]["status"] == "completed"


def test_scanner_dedupe_does_not_need_to_merge_an_identical_fallback_evidence():
    hits = _extract(
        "On July 29, 2026, the Company completed the acquisition of Firefly Bio, Inc."
    )
    assert len(hits) == 1
    merged = dedupe(hits)
    assert len(merged) == 1
    assert merged[0].title == f"{ACQUIRER} 完成收购 Firefly Bio"
    assert len(merged[0].evidence) == 1
    assert merged[0].evidence[0].url == URL
    assert merged[0].evidence[0].location == "paragraph 1"
