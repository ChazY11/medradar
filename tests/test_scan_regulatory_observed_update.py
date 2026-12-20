"""Regression: scan_regulatory must not refresh observed_update for verified-only runs."""
from tools.ops import scan_regulatory as sr

def test_observed_update_requires_new_or_updated():
    assert sr._observed_update({"inserted": 0, "updated": 0, "verified": 50}) is False
    assert sr._observed_update({"inserted": 1, "updated": 0, "verified": 0}) is True
    assert sr._observed_update({"inserted": 0, "updated": 1, "verified": 0}) is True
