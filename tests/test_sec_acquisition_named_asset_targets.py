"""Named technology/product-line assets must replace the generic 'certain assets related/associated' target.

Measured production SEC events:
- ev_6b75... TransMedics: certain assets related to lung and heart perfusion technology from Bridge to Life Ltd.
- ev_f8f4... LeMaitre Vascular: certain assets associated with the vascular graft and vessel treatment products portfolio
  (stored summary ends after 'of B.'; the target capture is cut at 91 chars leaving a dangling ' o').
Keep accounting nouns, seller names and the concurrent real-estate parcel rejection untouched.
"""
from __future__ import annotations

from medradar.intelligence.events.extract import _clean_target, _is_non_entity_target, extract_acquisitions

URL = "https://example.invalid/filing.htm"


def _extract(text: str, acquirer: str):
    return extract_acquisitions(text, acquirer_name=acquirer, source_url=URL, source_type="sec_10q")


def test_measured_bridge_to_life_purchase_targets_the_named_perfusion_technology_not_seller():
    text = (
        "On August 2, 2023 , the Company acquired certain assets related to lung and heart perfusion technology "
        "from Bridge to Life Ltd."
    )
    events = _extract(text, "TransMedics")
    assert len(events) == 1
    event = events[0]
    assert event.title == "TransMedics 收购 lung and heart perfusion technology"
    assert event.event_date == "2023-08-02"
    assert event.status == "completed"
    assert [(e.role, e.name) for e in event.entities] == [
        ("acquirer", "TransMedics"), ("target", "lung and heart perfusion technology")]
    assert event.entities[1].raw == (
        "certain assets related to lung and heart perfusion technology from Bridge to Life Ltd")
    assert all("Bridge to Life" not in e.name for e in event.entities)


def test_measured_lemaitre_asset_purchase_names_vascular_products_portfolio():
    text = (
        "Subsequent Events In addition to the subsequent events described in Notes 10 and 11, on October 14, 2026 , "
        "the Company completed the acquisition of certain assets associated with the vascular graft and vessel "
        "treatment products portfolio of B."
    )
    events = _extract(text, "LeMaitre Vascular")
    expected = "vascular graft and vessel treatment products portfolio"
    # The completed-acquisition rule and the third-party fallback used to emit
    # two objects with the same event_id for this one sentence. Keep the
    # specific filer event only, including the recovered named asset.
    assert len(events) == 1
    event = events[0]
    assert event.entities[1].name == expected
    assert event.event_date == "2026-10-14" and event.status == "completed"
    assert event.title == f"LeMaitre Vascular 完成收购 {expected}"
    # Raw evidence is verbatim, including the source's capture-cut trailing fragment; only target name is cleaned.
    assert event.entities[1].raw == f"certain assets associated with the {expected} o"


def test_truncation_cleanup_only_drops_dangling_fragment_for_full_length_capture():
    truncated = "certain assets associated with the vascular graft and vessel treatment products portfolio o"
    assert len(truncated) == 91
    assert _clean_target(truncated) == "vascular graft and vessel treatment products portfolio"
    short = "certain assets related to System X from Seller Inc."
    assert _clean_target(short) == "System X"


def test_named_asset_cleanup_does_not_turn_generic_accounting_phrases_into_events():
    for text in (
        "On May 1, 2026, the Company acquired certain assets related.",
        "On May 1, 2026, the Company completed the acquisition of certain assets associated with the Company.",
        "On May 1, 2026, the Company acquired certain assets related to from Seller Inc.",
    ):
        assert _extract(text, "Example") == [], text
    for generic in (
        "certain assets related", "certain assets related to", "certain assets associated", "certain assets associated with",
    ):
        assert _is_non_entity_target(generic) is True


def test_accounting_intangible_assets_and_real_estate_rejections_remain_in_force():
    assert _extract("On May 1, 2026, the Company acquired certain intangible assets for $ 961.", "Example") == []
    assert _extract(
        "Additionally, on January 8, 2026, the Company acquired two parcels adjacent to the Premises in Somerville, "
        "Massachusetts from the Landlord for $ 15.0 million each.", "TransMedics") == []
