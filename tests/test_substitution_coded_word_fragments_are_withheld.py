"""Substitution-coded PDF text must not publish readable-looking digits as device specs."""
from __future__ import annotations

from medradar.radar import specs


WHY = "garbled text: substitution-coded word fragments"

# Real K262765 clauses: the digits and unit letters are readable, while the surrounding words are
# glyph-substituted fragments. Keep the source wording intact: this is withholding, not decoding.
K262765_GLYPH_CLAUSE = "`iB}+B H BMi2HHB;2M+2 H;Q`Bi?Kb iQ /2i2+i bmbT2+i2/ + b2b Q7 i?2 7QHHQrBM;"
K262765_FRAGMENT_ONLY = "r?2M i?2 /2pB+2 Bb M2;"


def test_real_k262765_substituted_clause_with_backtick_and_brace_is_not_a_2m_2h_spec():
    diagnostics: dict = {}
    assert specs.extract_parameters(K262765_GLYPH_CLAUSE, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 2
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_statistics"] == 0
    assert diagnostics["excluded_boilerplate"] == 0
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {WHY}


def test_extreme_fragment_shape_without_backtick_or_brace_is_also_withheld():
    diagnostics: dict = {}
    assert specs.extract_parameters(K262765_FRAGMENT_ONLY, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {WHY}


def test_braces_in_a_readable_technical_label_do_not_withhold_the_value():
    text = "~13 lbs (6 kg) { Solid/wrapped:"
    diagnostics: dict = {}
    found = specs.extract_parameters(text, diagnostics=diagnostics)
    assert ("6", "kg") in [(item.value, item.unit) for item in found]
    assert diagnostics["excluded_unreadable"] == 0


def test_compact_numeric_units_and_dosage_schedule_are_not_withheld():
    for text, expected in (
        ("Red 660nm +laser 6 60 nm RB -011 :", ("660", "nm")),
        ("6×10s, 2×30s, 6×60s, 5×120s, 4×180s, 6×300s Case #2:", ("10", "s")),
        ("137mm x125mm x 94mm JN - 163B:", ("137", "mm")),
        ("The catheter has a tip diameter of 0.035 in and is rated to 1200 psi.", ("1200", "psi")),
    ):
        diagnostics: dict = {}
        found = specs.extract_parameters(text, diagnostics=diagnostics)
        assert expected in [(item.value, item.unit) for item in found]
        assert diagnostics["excluded_unreadable"] == 0


def test_compact_cm_exponent_followed_by_an_m_model_code_is_not_a_length_spec():
    # K263313's row lists laser models M -130, M -180A and M -300 after J/cm 2. The old fixture
    # expected ("2", "m") here, which encoded the very false positive fixed by PR2429's context guard.
    diagnostics: dict = {}
    found = specs.extract_parameters("M -130, M -180A:3J/cm 2 M -300:", diagnostics=diagnostics)
    assert found == []
    assert diagnostics["excluded_unreadable"] == 0
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_statistics"] == 0
