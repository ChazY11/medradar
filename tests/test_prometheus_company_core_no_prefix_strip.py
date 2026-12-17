"""PROMETHEUS Round 32: legal-suffix stripping must not remove brand prefixes like Co-Diagnostics."""
from __future__ import annotations

from medradar.radar.research import _company_name_core, _event_name_variants


def test_co_diagnostics_keeps_brand_prefix():
    assert _company_name_core("Co-Diagnostics, Inc.") == "CO-DIAGNOSTICS"
    variants = _event_name_variants("Co-Diagnostics")
    assert variants == ["Co-Diagnostics"]
    assert "DIAGNOSTICS" not in variants


def test_trailing_legal_suffixes_are_still_stripped():
    assert _company_name_core("Depuy, Inc.") == "DEPUY"
    assert _company_name_core("PHILIPS NORTH AMERICA LLC") == "PHILIPS NORTH AMERICA"
    assert "Farapulse" in _event_name_variants("Farapulse, Inc.")
    assert "Abbott Medical" in _event_name_variants("Abbott Medical (CRM-Sylmar)")
