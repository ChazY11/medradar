"""Bare uppercase G sizes needles; lowercase g measures mass."""
from __future__ import annotations

from medradar.radar import specs


def _found(text: str):
    result = specs.specs_from_sections("K1", {"device_description": text})
    return [(item.value, item.unit, item.quantity) for item in result.parameters]


def test_needle_gauge_sizes_are_gauge_not_grams():
    found = _found("Blood-collection needle gauge 21G, 23G, 25G.")
    assert ("21", "ga", "gauge") in found
    assert ("23", "ga", "gauge") in found
    assert ("25", "ga", "gauge") in found
    assert all(quantity != "mass" for _, _, quantity in found)
    grouped = specs.specs_from_sections("K1", {"indications": "21G, 23G, 25G Needle gauge:"})
    assert set(grouped.by_quantity) == {"gauge"}
    assert {p.value for p in grouped.parameters} == {"21", "23", "25"}
    assert all(p.unit == "ga" for p in grouped.parameters)


def test_uppercase_g_and_lowercase_grams_in_the_same_clause_keep_their_own_units():
    found = _found("The 25 g accessory includes a 22G needle and a 20G cannula.")
    assert ("25", "g", "mass") in found
    assert ("22", "ga", "gauge") in found
    assert ("20", "ga", "gauge") in found


def test_normalise_unit_distinguishes_case_without_changing_other_grams():
    assert specs.normalise_unit("G") == ("ga", "gauge")
    assert specs.normalise_unit("g") == ("g", "mass")
    assert specs.normalise_unit("mg") == ("mg", "mass")
    assert specs.normalise_unit("kg") == ("kg", "mass")
    assert specs.normalise_unit("MG") == ("mg", "mass")
    assert specs.normalise_unit("Fr") == ("Fr", "gauge")


def test_spaced_gauge_word_and_bare_G_remain_gauge_quantity():
    found = _found("Needle gauge sizes 21G, 23G, and 25 gauge.")
    assert ("21", "ga", "gauge") in found
    assert ("23", "ga", "gauge") in found
    assert ("25", "ga", "gauge") in found
