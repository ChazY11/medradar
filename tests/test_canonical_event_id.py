"""Regression: canonical_event_id uses official identifiers and ignores wording/date."""
from medradar.intelligence.events.schema import canonical_event_id

def test_canonical_event_id_identifiers():
    a = canonical_event_id({"k_number": "k263215", "window_days": 60})
    b = canonical_event_id({"k_number": "K263215"})
    assert a and a == b and a.startswith("cev_")
    assert canonical_event_id({"k_number": "K263216"}) != a
    assert canonical_event_id({"pma_number": "P250011", "supplement_number": "S005"}) != canonical_event_id({"pma_number": "P250011", "supplement_number": "S007"})
    assert canonical_event_id({"recall_number": "Z-0528-2027"}) != canonical_event_id({"recall_number": "Z-0529-2027"})
    assert canonical_event_id({"nct_id": "NCT05696444"})
    assert canonical_event_id({}) == ""


def test_canonical_event_id_includes_official_notice_reference():
    # MAT-005: MHRA FSN duplicates both had canonical_event_id=NULL.
    a = canonical_event_id({"notice_id": "41796131", "regulator": "英国 MHRA"})
    b = canonical_event_id({"notice_id": " 41796131 ", "product": "Alinity m System"})
    assert a and a == b and a.startswith("cev_")
    assert canonical_event_id({"notice_id": "41796132"}) != a
