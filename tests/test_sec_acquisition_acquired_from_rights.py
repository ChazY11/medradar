"""Explicit asset rights after an acquired-from seller phrase are a completed acquisition.

Final Phase III production replay left two real Lantheus SEC rows with zero events after the seller phrase was
correctly rejected as a target:
- ev_3a19570a...: "On July 3, 2024, the Company acquired from Life Molecular Imaging (now known as Lantheus
  Biosciences) th e global rights to RM2, ..."
- ev_865e0115...: the same completed purchase with seller "Lantheus Biosciences" and no parenthetical alias.

The dedicated grammar consumes seller metadata and PDF/OCR spacing, then captures only an explicit rights-to-asset
object. The seller phrase stays non-entity; ordinary acquired-from sentences without that object remain rejected.
"""
from __future__ import annotations

from medradar.intelligence.events.extract import extract_acquisitions

URL = "https://example.invalid/filing.htm"


def _extract(text: str, acquirer: str = "Lantheus"):
    return extract_acquisitions(text, acquirer_name=acquirer, source_url=URL, source_type="sec_10q")


def test_measured_rm2_with_seller_alias_and_split_the_recovers_one_completed_asset_event():
    text = (
        "RM2 Asset Purchase On July 3, 2024, the Company acquired from Life Molecular Imaging "
        "(now known as Lantheus Biosciences) th e global rights to RM2, a gastrin-releasing peptide "
        "receptor-targeting agent, including the associated novel, clinical-stage radiotherapeutic pair."
    )
    events = _extract(text)
    assert len(events) == 1
    event = events[0]
    assert event.title == "Lantheus 收购 RM2"
    assert event.event_date == "2024-07-03"
    assert event.status == "completed"
    assert event.confidence == 0.80
    assert event.importance == 0.55
    assert [(e.role, e.name) for e in event.entities] == [("acquirer", "Lantheus"), ("target", "RM2")]
    assert event.entities[1].raw == "global rights to RM2"
    assert "Life Molecular Imaging" not in {e.name for e in event.entities}
    assert "Life Molecular Imaging" in event.evidence[0].quote


def test_measured_rm2_without_alias_uses_same_asset_target_and_keeps_raw_phrase():
    text = (
        "RM2 Asset Purchase On July 3, 2024, the Company acquired from Lantheus Biosciences "
        "th e global rights to RM2, a gastrin-releasing peptide receptor-targeting agent."
    )
    event = _extract(text)[0]
    assert event.title == "Lantheus 收购 RM2"
    assert event.event_date == "2024-07-03"
    assert [(e.role, e.name) for e in event.entities] == [("acquirer", "Lantheus"), ("target", "RM2")]
    assert event.entities[1].raw == "global rights to RM2"


def test_first_person_acquired_from_punctuated_seller_and_worldwide_rights_uses_named_asset():
    event = _extract(
        "On May 1, 2026, we acquired from Seller Inc. the worldwide rights to FutureAsset platform.",
        "Example Holdings Inc.")[0]
    assert event.title == "Example Holdings Inc. 收购 FutureAsset platform"
    assert event.event_date == "2026-05-01"
    assert event.status == "completed"
    assert [(e.role, e.name) for e in event.entities] == [
        ("acquirer", "Example Holdings Inc."), ("target", "FutureAsset platform")]
    assert event.entities[1].raw == "worldwide rights to FutureAsset platform"


def test_acquired_from_without_explicit_rights_object_remains_zero_events():
    assert _extract("On May 1, 2026, the Company acquired from Seller Inc. a manufacturing facility.") == []
    assert _extract("On May 1, 2026, the Company acquired from Seller Inc. the assets of Beta product line.") == []
    assert _extract("Recently the Company acquired from Seller Inc. global rights to Unsafe To Date Asset.") == []
