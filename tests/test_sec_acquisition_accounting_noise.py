"""Round185: reject SEC financial-note sentence fragments as acquisition actors/targets.

Measured production 2026-12-30: among 68 sec_edgar acquisitions, accounting prose such as
"excluding amortization of acquired technology" and targets "an intangible asset"/"IPR&D"/
"contracts"/"by the Company" became events. Keep narrow: real asset/technology-platform
purchases and membership-interest company targets must still extract.
"""
from __future__ import annotations

import pytest

from medradar.intelligence.events.extract import _looks_like_prose, extract_acquisitions

URL = "https://example.invalid/filing.htm"


def _extract(text: str) -> list:
    return extract_acquisitions(text, acquirer_name="Example Holdings Inc.", source_url=URL, source_type="sec_10q")


@pytest.mark.parametrize("text", [
    "On June 30, 2026, we completed our acquisition of an intangible asset for $961,035.",
    "On May 18, 2026, we completed our acquisition of contracts and intellectual property assets for $1.",
    "On April 24, 2026, we completed our acquisition of IPR&D.",
    "On March 31, 2026, we completed our acquisition of Intangible Assets The Company records goodwill when consideration paid.",
    "On May 2, 2026, we completed our acquisition of technology.",
])
def test_accounting_line_items_do_not_become_acquisition_targets(text):
    assert _extract(text) == []


@pytest.mark.parametrize("text", [
    "On December 31, 2025 and 2024, respectively acquired trademarks associated with MD Ortho.",
    "On December 31, 2025, excluding amortization of acquired technology, depreciation was $14.",
    "On December 31, 2024, from the activities of the acquired entities since October 1, revenue was $1.",
    "On October 4, 2023, Zomedica assumed the lease obligations of QBT when it acquired the company from Qorvo.",
])
def test_financial_sentence_fragments_do_not_become_third_party_acquirers(text):
    assert _extract(text) == []


def test_dated_lowercase_fragment_with_we_is_not_a_third_party_acquirer():
    # Regression: this fragment used to pass the third-party guard merely
    # because it contained "we", duplicating the second deal with the first
    # deal's date. Pure first-person clauses are normalized before this guard.
    assert _looks_like_prose("and effective December 31, 2023, we") is True
    keep = _extract("On October 16, 2023, Acme Holdings acquired 100 percent of Harbor Robotics Ltd.")[0]
    assert keep.entities[0].name == "Acme Holdings"
    assert keep.entities[1].name == "Harbor Robotics Ltd"


def test_subordinate_clause_resolves_to_real_third_party_actor():
    third = _extract("On February 12, 2021, pursuant to which Longview acquired Butterfly Network, Inc.")[0]
    assert third.entities[0].name == "Longview"
    assert third.entities[1].name == "Butterfly Network"


def test_product_obtained_through_prior_acquisition_is_not_a_new_period_end_deal():
    """Measured production ev_e106: the IRRA flow product came with the Q4 2025 IRRAS acquisition.

    The preceding comparison is for nine months ended September 30, 2026; that fiscal period-end is not
    the transaction date of a new acquisition. Reject this prior-acquisition narrative, not the real IRRAS deal.
    """
    production = (
        "The increase is driven primarily by additional revenues due to sales of the 29 IRRA flow product as well as "
        "the introduction of our 3.0 operating room navigation software, which has positively impacted procedural "
        "volumes in the operating room during the nine months ended September 30, 2026, compared to the same period "
        "in 2025. We acquired the IRRA flow product in connection with our acquisition of IRRAS in the fourth "
        "quarter of 2025."
    )
    assert _extract(production) == []
    assert _extract(
        "For the nine months ended September 30, 2026, compared to the same period in 2025. We acquired the "
        "IRRA flow product in connection with our prior acquisition of IRRAS.") == []


def test_compared_period_clause_without_prior_acquisition_reference_still_recovers_filer():
    event = _extract(
        "For the nine months ended September 30, 2026, compared to the same period in 2025. "
        "We acquired Harbor Robotics Ltd.")[0]
    assert event.entities[0].name == "Example Holdings Inc."
    assert event.entities[1].name == "Harbor Robotics Ltd"
    assert event.status == "completed"


def test_membership_interest_purchase_recovers_the_real_company():
    event = _extract("On October 4, 2023, Zephyr Medical Inc. acquired all of the outstanding membership interests of Harbor Diagnostics LLC.")[0]
    assert event.entities[1].name == "Harbor Diagnostics LLC", event.entities[1].name
    assert event.entities[0].name == "Zephyr Medical Inc"
    assert "membership interests" in event.entities[1].raw


@pytest.mark.parametrize(("text", "expected"), [
    ("On August 2, 2023, we completed our acquisition of certain assets related to lung perfusion technology from Bright Labs Ltd.",
     "lung perfusion technology"),
    ("On May 1, 2026, we completed our acquisition of technology platform from Bright Labs Ltd.",
     "technology platform"),
    ("On May 1, 2026, we completed our acquisition of contract manufacturing business from Bright Labs Ltd.",
     "contract manufacturing business"),
])
def test_real_asset_and_platform_purchases_are_not_swept(text, expected):
    events = _extract(text)
    assert len(events) == 1
    assert events[0].entities[1].name == expected
