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
