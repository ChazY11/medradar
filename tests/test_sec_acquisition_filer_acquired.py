"""Completed first-person acquisitions must not disappear because the subject is "we".

Measured in the exact production SEC rows excluded from the current extraction on 2026-12-30:
- GKE filing: "... effective December 31, 2023, we acquired 100% of the outstanding shares of Beijing GKE ..."
- AffloVest filing: "On September 8, 2021, we acquired the assets of the AffloVest airway clearance product line."
The third-party pattern expects a longer proper-name-shaped subject and missed the two-letter pronoun.
Replaying those three rows through the final extractor produced zero events. Keep a separate dated filer path
and recover the named product line instead of storing the accounting noun "assets".
"""
from __future__ import annotations

from medradar.intelligence.events.extract import extract_acquisitions

URL = "https://example.invalid/filing.htm"
ACQUIRER = "Example Holdings Inc."


def _extract(text: str):
    return extract_acquisitions(text, acquirer_name=ACQUIRER, source_url=URL, source_type="sec_10q")


def test_dated_we_acquired_recovers_both_transactions_in_the_same_paragraph():
    text = (
        "Year ended March 31, 2024 Acquisition We acquired 100% of the outstanding shares of GKE GmbH and SAL GmbH "
        "on October 16, 2023, and effective December 31, 2023, we acquired 100% of the outstanding shares of "
        "Beijing GKE Science & Technology Co."
    )
    events = _extract(text)
    assert len(events) == 2
    first, event = events
    assert first.title == f"{ACQUIRER} 收购 100% GKE GmbH and SAL GmbH"
    assert first.event_date == "2023-10-16"
    assert first.status == "completed"
    assert first.confidence == 0.90
    assert [(e.role, e.name) for e in first.entities] == [
        ("acquirer", ACQUIRER), ("target", "GKE GmbH and SAL GmbH")]
    assert first.entities[1].raw == "the outstanding shares of GKE GmbH and SAL GmbH"
    assert first.extra["ownership_percent"] == 100
    assert "We acquired 100% of the outstanding shares of GKE GmbH and SAL GmbH on October 16, 2023" in first.evidence[0].quote
    assert event.title == f"{ACQUIRER} 收购 100% Beijing GKE Science & Technology Co"
    assert event.event_date == "2023-12-31"
    assert event.status == "completed"
    assert event.confidence == 0.90
    assert [(e.role, e.name) for e in event.entities] == [
        ("acquirer", ACQUIRER), ("target", "Beijing GKE Science & Technology Co")]
    assert event.entities[1].raw == "the outstanding shares of Beijing GKE Science & Technology Co"
    assert event.extra["ownership_percent"] == 100


def test_trailing_effective_date_also_recovers_the_first_transaction():
    text = (
        "We acquired 100 % of the outstanding shares of GKE GmbH and SAL GmbH effective October 16, 2023, "
        "and effective December 31, 2023, we acquired 100 % of the outstanding shares of Beijing GKE Science & Technology Co."
    )
    events = _extract(text)
    assert [(e.entities[1].name, e.event_date) for e in events] == [
        ("GKE GmbH and SAL GmbH", "2023-10-16"),
        ("Beijing GKE Science & Technology Co", "2023-12-31"),
    ]


def test_dated_we_acquired_keeps_named_product_line_from_assets_of_phrase():
    event = _extract(
        "On September 8, 2021, we acquired the assets of the AffloVest airway clearance product line.")[0]
    assert event.title == f"{ACQUIRER} 收购 AffloVest airway clearance product line"
    assert event.event_date == "2021-09-08"
    assert event.status == "completed"
    assert [(e.role, e.name) for e in event.entities] == [
        ("acquirer", ACQUIRER), ("target", "AffloVest airway clearance product line")]
    assert event.entities[1].raw == "the assets of the AffloVest airway clearance product line"


def test_asset_of_cleanup_trims_cash_tail_but_keeps_product_words():
    event = _extract(
        "On May 1, 2026, we acquired certain assets of the Ready for Life platform for cash consideration "
        "of approximately $ 250 million.")[0]
    assert event.entities[1].name == "Ready for Life platform"
    assert event.entities[1].raw.startswith("certain assets of the Ready for Life platform for cash consideration")
    assert event.entities[1].raw.endswith("$ 250")


def test_third_party_assets_of_product_line_uses_the_same_clean_target():
    event = _extract(
        "On May 1, 2026, Example Acquirer Ltd. acquired the assets of the Beta diagnostic platform.")[0]
    assert event.entities[0].name == "Example Acquirer Ltd"
    assert event.entities[1].name == "Beta diagnostic platform"


def test_measured_rpm3d_asset_purchase_names_asset_instead_of_generic_certain_assets():
    event = _extract(
        "On June 12, 2023 , the Company acquired certain assets of RPM-3D that included an earn-out payment "
        "related to the technological advancements and patent milestones, which was paid on January 15, 2025.")[0]
    assert event.title == f"{ACQUIRER} 收购 RPM-3D"
    assert event.event_date == "2023-06-12"
    assert event.status == "completed"
    assert event.entities[1].name == "RPM-3D"
    assert event.entities[1].raw.startswith("certain assets of RPM-3D that included an earn-out payment")


def test_we_acquired_still_rejects_accounting_noise_and_bare_assets():
    assert _extract("On May 1, 2026, we acquired an intangible asset for $ 961.") == []
    assert _extract("On May 1, 2026, we acquired certain intangible assets for $ 961.") == []
    assert _extract("On May 1, 2026, we acquired the assets.") == []
    assert _extract("On May 1, 2026, we acquired certain assets.") == []


def test_undated_narrative_we_acquired_is_not_given_an_invented_date():
    assert _extract(
        "During the year ended December 31, 2025, we acquired the assets of the AffloVest airway clearance "
        "product line for $ 40 million.") == []
