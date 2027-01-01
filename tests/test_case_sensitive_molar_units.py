"""Molar concentration symbols are case-sensitive and must not collapse into length units."""
from __future__ import annotations

import pytest

from medradar.radar import specs


@pytest.mark.parametrize(
    ("raw", "expected"),
    (
        ("mM", ("mM", "concentration")),
        ("uM", ("µM", "concentration")),
        ("µM", ("µM", "concentration")),
        ("μM", ("µM", "concentration")),
        ("nM", ("nM", "concentration")),
        ("mm", ("mm", "length")),
        ("µm", ("µm", "length")),
        ("μm", ("µm", "length")),
        ("nm", ("nm", "length")),
        ("m", ("m", "length")),
        ("s", ("s", "time")),
        ("h", ("h", "time")),
    ),
)
def test_molar_units_are_case_sensitive_while_lowercase_length_time_units_survive(raw: str, expected: tuple[str, str]):
    assert specs.normalise_unit(raw) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    (
        ("buffered saline solution, 1 mM EDTA, 0.1% (w/v)", [("1", "mM", "concentration")]),
        ("10 nM analyte in plasma", [("10", "nM", "concentration")]),
        ("5 uM inhibitor", [("5", "µM", "concentration")]),
        ("5 µM inhibitor", [("5", "µM", "concentration")]),
        ("2.5 μM inhibitor", [("2.5", "µM", "concentration")]),
        ("24 h shelf life", [("24", "h", "time")]),
        ("5 s response time", [("5", "s", "time")]),
        ("3 m cable", [("3", "m", "length")]),
    ),
)
def test_real_molar_and_lowercase_unit_clauses_extract_the_right_quantity(text: str, expected: list):
    assert [(p.value, p.unit, p.quantity) for p in specs.extract_parameters(text)] == expected


def test_millimolar_is_reported_as_concentration_not_a_millimetre_length():
    found = specs.extract_parameters("buffered saline solution, 1 mM EDTA, 0.1% (w/v)")
    assert len(found) == 1
    assert (found[0].value, found[0].unit, found[0].quantity) == ("1", "mM", "concentration")


def test_existing_case_variants_and_gauge_remain_supported():
    assert specs.normalise_unit("MMHG") == ("mmHg", "pressure")
    assert specs.normalise_unit("KG") == ("kg", "mass")
    assert specs.normalise_unit("KHz") == ("kHz", "frequency")
    assert specs.normalise_unit("MG") == ("mg", "mass")
    assert specs.normalise_unit("G") == ("ga", "gauge")
    canonical = {unit for unit, _quantity in specs._CASE_SENSITIVE_UNITS.values()}
    assert canonical <= set(specs.PLAUSIBLE)
