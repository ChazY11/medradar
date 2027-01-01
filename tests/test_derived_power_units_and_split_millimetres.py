"""pdftotext-separated powers and split millimetres keep their real dimensions."""

from __future__ import annotations

import pytest

from medradar.radar import specs


def test_square_centimetres_are_area_not_length() -> None:
    diagnostics: dict = {}
    found = specs.extract_parameters(
        "Kerecis Express is offered in two configurations: 19 cm 2 (500 mg) and 38 cm 2 (1000 mg).",
        diagnostics=diagnostics,
    )
    triples = [(p.value, p.unit, p.quantity) for p in found]
    assert triples == [
        ("19", "cm²", "area"),
        ("500", "mg", "mass"),
        ("38", "cm²", "area"),
        ("1000", "mg", "mass"),
    ]
    assert diagnostics["rejected"] == diagnostics["excluded_unreadable"] == 0


def test_cubic_feet_are_volume_not_a_diameter() -> None:
    diagnostics: dict = {}
    found = specs.extract_parameters(
        "(Diameter x Depth) 249mm x 450mm Chamber Volume 0.78 ft 3 (22 liters) Max.",
        diagnostics=diagnostics,
    )
    assert [(p.value, p.unit, p.quantity) for p in found] == [
        ("249", "mm", "diameter"),
        ("450", "mm", "diameter"),
        ("0.78", "ft³", "volume"),
    ]
    assert diagnostics["rejected"] == diagnostics["excluded_unreadable"] == 0


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Tray dimensions 15 x 7 x 1 in ( 380 x 188 x 20m m) Number of trays 3", ("20", "mm", "length")),
        ("Targeted lesions are saccular untreated aneurysm over 3m m in size.", ("3", "mm", "length")),
        ("Detector dimension 358.4 m m x 430.1 mm with 2,560 x 3,072 pixels", ("358.4", "mm", "length")),
        ("Detector dimension 358.4 m m x 430.1 mm with 2,560 x 3,072 pixels", ("430.1", "mm", "length")),
    ],
)
def test_split_millimetre_symbol_is_not_published_as_metres(text: str, expected: tuple[str, str, str]) -> None:
    diagnostics: dict = {}
    found = specs.extract_parameters(text, diagnostics=diagnostics)
    assert expected in [(p.value, p.unit, p.quantity) for p in found]
    assert all(p.unit != "m" for p in found)
    assert diagnostics["rejected"] == diagnostics["excluded_unreadable"] == 0


def test_explicit_caret_power_is_recognised_for_supported_length_bases() -> None:
    found = specs.extract_parameters("Active area 12 cm^2; chamber 5 ft^3.")
    assert [(p.value, p.unit, p.quantity) for p in found] == [
        ("12", "cm²", "area"),
        ("5", "ft³", "volume"),
    ]


@pytest.mark.parametrize(
    "text",
    [
        # The trailing digit starts another number, not a power.
        "Dimension (Length) 3.5 to 10 mm 3.5 to 10 mm.",
        "Detector dimension 430.1 mm 2,560 x 3,072 pixels.",
        # The trailing digit is the start of a range.
        "Spot Size 2-10mm 2-10mm SAME.",
        # The next measurement starts with 3, or the word starts with m.
        "The cycle is 3 min 3 min SAME.",
        "The range is 10 mm 3 years maximum.",
        "Reach 3 m maximum.",
        # Already-supported ordinary base units.
        "The catheter is 10 mm and the cable is 3 m long.",
    ],
)
def test_range_tails_next_measurements_and_plain_base_units_are_not_powers(text: str) -> None:
    found = specs.extract_parameters(text)
    assert all(p.quantity not in {"area", "volume"} for p in found)


def test_supported_powered_units_all_have_plausibility_bounds() -> None:
    canonical = {unit for unit, _quantity in specs._POWERED_UNITS.values()}
    assert canonical <= set(specs.PLAUSIBLE) - set(specs.NON_NUMERIC_UNITS)
