"""First-person completed acquisitions with a trailing transaction date.

Measured production SEC paragraph (Mesa Laboratories FY2026 10-K) states two
completed purchases in one sentence:

  We acquired 100% of the outstanding shares of GKE GmbH and SAL GmbH on
  October 16, 2023, and effective December 31, 2023, we acquired 100% of the
  outstanding shares of Beijing GKE Science & Technology Co.

The leading-date path recovers only Beijing GKE. Keep a narrow trailing-date
path for an explicit first-person filer, preserving both transactions without
inventing a date or turning accounting/passive prose into an acquisition.
"""
from __future__ import annotations

from medradar.intelligence.events.extract import extract_acquisitions

URL = "https://example.invalid/filing.htm"
ACQUIRER = "Example Holdings Inc."


def _extract(text: str):
    return extract_acquisitions(text, acquirer_name=ACQUIRER, source_url=URL, source_type="sec_10k")


def test_trailing_date_recovers_completed_equity_purchase_and_keeps_ownership_share():
    events = _extract("We acquired 100% of the outstanding shares of Northstar Surgical Holdings on March 2, 2024.")
    assert len(events) == 1
    event = events[0]
    assert event.title == f"{ACQUIRER} 收购 100% Northstar Surgical Holdings"
    assert event.event_date == "2024-03-02"
    assert event.status == "completed"
    assert event.confidence == 0.90
    assert event.entities[1].name == "Northstar Surgical Holdings"
    assert event.entities[1].raw == "the outstanding shares of Northstar Surgical Holdings"
    assert event.extra["ownership_percent"] == 100


def test_trailing_date_recovers_named_asset_purchase_without_counting_words():
    events = _extract("We acquired the assets of the Beta diagnostic platform on May 1, 2026.")
    assert len(events) == 1
    assert events[0].title == f"{ACQUIRER} 收购 Beta diagnostic platform"
    assert events[0].event_date == "2026-05-01"
    assert events[0].entities[1].raw == "the assets of the Beta diagnostic platform"


def test_two_dates_in_one_paragraph_stay_attached_to_their_own_targets():
    events = _extract(
        "We acquired 100% of the outstanding shares of Alpha Systems GmbH and Beta Systems GmbH on October 16, 2023, "
        "and effective December 31, 2023, we acquired 100% of the outstanding shares of Gamma Sciences Co."
    )
    assert [(e.entities[1].name, e.event_date) for e in events] == [
        ("Alpha Systems GmbH and Beta Systems GmbH", "2023-10-16"),
        ("Gamma Sciences Co", "2023-12-31"),
    ]
    assert all(e.status == "completed" for e in events)
    assert "Gamma" not in events[0].entities[1].name
    assert "Gamma" not in events[0].entities[1].raw


def test_trailing_date_still_rejects_accounting_noise_and_bare_assets():
    assert _extract("We acquired certain intangible assets for $ 961,035 on May 1, 2026.") == []
    assert _extract("We acquired certain assets on May 1, 2026.") == []
    assert _extract("We acquired the assets on May 1, 2026.") == []
    assert _extract("We acquired two parcels adjacent to the premises on May 1, 2026.") == []


def test_no_trailing_or_leading_transaction_date_is_left_undated():
    assert _extract("We acquired the assets of the Beta diagnostic platform during fiscal 2024.") == []
    assert _extract("During fiscal 2024, we acquired the assets of the Beta diagnostic platform.") == []


def test_passive_glossary_and_non_acquisition_narrative_are_not_new_events():
    assert _extract("Beta Medical, which was acquired by the Company on January 5, 2024, develops catheter systems.") == []
    assert _extract("We acquired FDA clearance for the Beta Platform on May 1, 2026.") == []
