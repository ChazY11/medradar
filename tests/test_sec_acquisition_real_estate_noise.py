"""R197: real-estate parcel purchases must not enter device-industry acquisition events."""
from medradar.intelligence.events.extract import _is_non_entity_target, extract_acquisitions


def _extract(text, acquirer="unused filer"):
    return extract_acquisitions(text, acquirer_name=acquirer, source_url="https://www.sec.gov/x.htm", source_type="sec_10q")


def test_measured_transmedics_two_parcels_purchase_is_not_a_company_acquisition():
    text = (
        "Additionally, on January 8, 2026, the Company acquired two parcels adjacent to the Premises "
        "in Somerville, Massachusetts from the Landlord and an entity affiliated with the Landlord for "
        "$ 15.0 million each."
    )
    assert _extract(text, "TransMedics") == []
    assert _is_non_entity_target("two parcels adjacent") is True


def test_counted_land_units_are_rejected_but_real_companies_with_property_like_names_still_extract():
    for text in (
        "On May 1, 2026, Example Inc. acquired approximately 12 acres of land in Ohio.",
        "On May 1, 2026, Example Inc. acquired three hectares of vacant land.",
        "On May 1, 2026, Example Inc. acquired four tracts of land for a warehouse.",
    ):
        assert _extract(text, "Example Inc") == [], text
    control = _extract("On May 1, 2026, Example Inc. acquired Parcel Genomics Inc. for $500 million.", "unused filer")
    assert len(control) == 1
    assert [(e.role, e.name) for e in control[0].entities] == [("acquirer", "Example Inc"), ("target", "Parcel Genomics Inc")]
    # A genuine medtech product-line asset purchase is untouched.
    real = _extract("On May 1, 2026, we acquired the assets of the AffloVest airway clearance product line.", "Example Inc")
    assert len(real) == 1 and real[0].entities[1].name == "AffloVest airway clearance product line"
