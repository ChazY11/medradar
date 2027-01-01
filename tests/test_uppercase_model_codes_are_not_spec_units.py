"""Uppercase model codes, standard labels and modality names must not be published as units."""
from __future__ import annotations

import pytest

from medradar.radar import specs


@pytest.mark.parametrize(
    ("clause", "forbidden"),
    (
        ("Class 1M Same Similar; no optical safety precautions required.", ("1", "m", "length")),
        ("for model DC07, DC07M, DC09F, DC10M DC0 8M has 2 pcs of battery", ("8", "m", "length")),
        ("M -130, M -180A:3J/cm 2 M -300: 7.5J/cm 2 F21151~5", ("2", "m", "length")),
        ("different*1 MG-012FA:405mm AL-012Q:450mm", ("1", "mg", "mass")),
        ("Different*1 MG -012 F:10.15kg", ("1", "mg", "mass")),
        ("Height MG-012F:1040*650*940mm Different*1 MG-012FA:1020*640*930mm", ("1", "mg", "mass")),
        ("Meets ASTM D6319 -19 S : 80 +/- 10mm M : 95 +/- 10 mm", ("19", "s", "time")),
        ("Meets ASTM D6319 -10 S : 80 +/- 10mm", ("10", "s", "time")),
        ("Classification Reg 21 CFR 872.6660 21 CFR 872.6660\nS ame\nFDA Product Code", ("872.6660", "s", "time")),
        ("5 1.3 S UBSTANTIAL EQUIVALENCE", ("1.3", "s", "time")),
        ("Manufacturer / Model IAE / RTM 780 H EXTRON 3", ("780", "h", "time")),
        ("XTRON 5, EXTRON 7 : IAE / RTM 780 H - - Equivalent Radiographic Mode", ("780", "h", "time")),
        ("Correlation (CR6-45NM < Intended Cameras) Objective", ("45", "nm", "length")),
        ("Classification Number Sec 870.2700 Sec 870.2700 Identical", ("870.2700", "s", "time")),
        ("was performed on 40 CT scans.", ("40", "ct", "other")),
    ),
)
def test_model_codes_standard_labels_and_modalities_are_not_specifications(clause: str, forbidden: tuple):
    found = [(p.value, p.unit, p.quantity) for p in specs.extract_parameters(clause)]
    assert forbidden not in found


def test_neighbouring_real_dimensions_and_mass_in_the_same_clauses_survive():
    astm = specs.extract_parameters("Meets ASTM D6319 -19 S : 80 +/- 10mm M : 95 +/- 10 mm")
    found = [(p.value, p.unit, p.quantity) for p in astm]
    assert ("10", "mm", "length") in found

    stroller = specs.extract_parameters("different*1 MG-012FA:405mm AL-012Q:450mm Different*1 MG -012 F:10.15kg")
    found = [(p.value, p.unit, p.quantity) for p in stroller]
    assert ("405", "mm", "length") in found
    assert ("450", "mm", "length") in found
    assert ("10.15", "kg", "mass") in found


def test_98_m_laser_model_suffix_is_not_counted_as_even_a_rejected_length():
    diagnostics: dict = {}
    assert specs.extract_parameters("98 M -130:", diagnostics=diagnostics) == []
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_unreadable"] == 0
    assert diagnostics["excluded_statistics"] == 0
    assert diagnostics["excluded_boilerplate"] == 0


@pytest.mark.parametrize(
    ("clause", "expected"),
    (
        ("5 M cable", ("5", "m", "length")),
        ("24 H shelf life", ("24", "h", "time")),
        ("5 S response time", ("5", "s", "time")),
        ("1200 mL/h at 5 sec", ("1200", "mL/h", "flow")),
        ("1200 mL/h at 5 sec", ("5", "s", "time")),
        ("21G, 23G, 25G needle gauge", ("21", "ga", "gauge")),
        ("weight 10 MG", ("10", "mg", "mass")),
        ("wavelength 450 NM", ("450", "nm", "length")),
        ("wait 5 Sec", ("5", "s", "time")),
    ),
)
def test_plain_uppercase_units_keep_their_existing_mappings(clause: str, expected: tuple):
    found = [(p.value, p.unit, p.quantity) for p in specs.extract_parameters(clause)]
    assert expected in found


def test_normalise_unit_itself_is_unchanged_for_ambiguous_uppercase_tokens():
    assert specs.normalise_unit("M") == ("m", "length")
    assert specs.normalise_unit("S") == ("s", "time")
    assert specs.normalise_unit("H") == ("h", "time")
    assert specs.normalise_unit("MG") == ("mg", "mass")
    assert specs.normalise_unit("NM") == ("nm", "length")
    assert specs.normalise_unit("Sec") == ("s", "time")
    assert specs.normalise_unit("CT") == ("ct", "other")
    assert specs.normalise_unit("G") == ("ga", "gauge")
