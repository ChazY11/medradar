"""Slash-denominator units must keep their real quantity instead of degrading to the numerator unit."""
from __future__ import annotations

import pytest

from medradar.radar import specs


@pytest.mark.parametrize(
    ("raw", "expected"),
    (
        ("mg/dL", ("mg/dL", "concentration")),
        ("MG/DL", ("mg/dL", "concentration")),
        ("g/L", ("g/L", "concentration")),
        ("G/L", ("g/L", "concentration")),
        ("µg/mL", ("µg/mL", "concentration")),
        ("μg/mL", ("µg/mL", "concentration")),
        ("ug/ml", ("µg/mL", "concentration")),
        ("mg/glove", ("mg/glove", "mass_per_glove")),
        ("mL/h/site", ("mL/h/site", "flow_per_site")),
        ("µg/cm²", ("µg/cm²", "areal_density")),
        ("µg/cm2", ("µg/cm²", "areal_density")),
        ("m/z", ("m/z", "mass_to_charge")),
        ("mW/cm 2", ("mW/cm²", "power_density")),
        ("mW/cm²", ("mW/cm²", "power_density")),
    ),
)
def test_normalise_compound_units_keeps_denominator(raw: str, expected: tuple[str, str]):
    assert specs.normalise_unit(raw) == expected


@pytest.mark.parametrize(
    ("text", "value", "unit", "quantity"),
    (
        ("Carfilzomib 0.479 mg/dL Ixazomib 0.0183 mg/dL", "0.479", "mg/dL", "concentration"),
        ("0.308 88.9 g/L IgA:", "88.9", "g/L", "concentration"),
        ("MIC = 8 µg/mL should be retested by an alternative method.", "8", "µg/mL", "concentration"),
        ("The cumulative permeation was 516.00 µg/cm² at 240 minutes.", "516.00", "µg/cm²", "areal_density"),
        ("within ± 4 m/z of the original m/z value.", "4", "m/z", "mass_to_charge"),
        ("Ø 5 mW/cm 2 Ø 5 mW/cm 2 Ø", "5", "mW/cm²", "power_density"),
        ("average of 0.4 mg/glove within the limit.", "0.4", "mg/glove", "mass_per_glove"),
        ("up to 15 mL/h/site for initial infusions.", "15", "mL/h/site", "flow_per_site"),
    ),
)
def test_real_compound_clauses_publish_the_full_unit(text: str, value: str, unit: str, quantity: str):
    found = specs.extract_parameters(text)
    assert (value, unit, quantity) in [(p.value, p.unit, p.quantity) for p in found]
    assert all(p.unit != unit.split("/")[0] for p in found)


def test_plain_base_units_and_existing_compounds_still_parse_as_before():
    found = specs.extract_parameters(
        "Battery 25.2V/10.4Ah, rate 1200 mL/h, volume 5 mL, dose 25 mg/mL, "
        "pressure 154 mEq/L, needle 21G, mass 35 g."
    )
    assert [(p.value, p.unit, p.quantity) for p in found] == [
        ("25.2", "V", "voltage"),
        ("1200", "mL/h", "flow"),
        ("5", "mL", "volume"),
        ("25", "mg/mL", "concentration"),
        ("154", "mEq/L", "concentration"),
        ("21", "ga", "gauge"),
        ("35", "g", "mass"),
    ]


def test_every_compound_canonical_unit_has_declared_plausibility_bounds():
    canonical = {unit for unit, _quantity in specs.COMPOUND_UNITS.values()}
    assert canonical <= set(specs.PLAUSIBLE)
