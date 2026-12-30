"""Mixed-readable clauses carrying a +29 shifted-font fragment must not publish their numeric hits as specs."""
from __future__ import annotations

from medradar.radar import specs
from medradar.radar.pdf_shift import _shift_chars


SEAT_DEPTH = (
    "Seat depth\n330 mm\nNot publicly availabl e\n345 mm\n"
    "7KH\x03 SUHGLFDWH\x03 GHYLFH¶V\x03 VHDW\x03 GHSWK\x03 LV\x03 not publicly available."
)
WEIGHT = "7KH VXEMHFW GHYLFH¶V EDWWHU\\ ZHLJKV 1.8 kg."
STORAGE_STABILITY = (
    "x Long-WHUP VWDELOLW\\ VWXG\\ IRU SODVPD VDPSOHV VWRUHG DW -80°C "
    "is still in process and is currently at 6 months."
)


def test_actual_k260664_shifted_seat_clause_withholds_both_numeric_candidates():
    diagnostics: dict = {}
    assert specs.extract_parameters(SEAT_DEPTH, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 2
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_statistics"] == 0
    assert diagnostics["excluded_boilerplate"] == 0
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {
        "garbled text: shifted-font words"
    }
    result = specs.specs_from_sections("K260664", {"bench_testing": SEAT_DEPTH})
    assert result.parameters == []
    assert result.unreadable == 2


def test_shifted_phrase_with_only_one_readable_number_is_still_withheld_not_decoded_as_fact():
    diagnostics: dict = {}
    assert specs.extract_parameters(WEIGHT, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {
        "garbled text: shifted-font words"
    }


def test_backslash_encoded_y_is_kept_inside_the_shifted_word_not_treated_as_a_boundary():
    assert _shift_chars("VWDELOLW\\") == "stability"
    words = specs._shifted_font_words(STORAGE_STABILITY)
    assert {"term", "stability", "study", "for", "plasma", "samples", "stored"} <= words
    diagnostics: dict = {}
    assert specs.extract_parameters(STORAGE_STABILITY, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {
        "garbled text: shifted-font words"
    }


def test_detector_recalls_distinct_words_but_ignores_numbers_and_partial_letters():
    assert specs._shifted_font_words(SEAT_DEPTH) == {"the", "predicate", "device", "seat", "depth"}
    assert _shift_chars("7KH") == "The"
    # Pure numeric tokens can decode to an English word by coincidence and must not count.
    assert _shift_chars("127") == "NOT"
    assert specs._shifted_font_words("Overflow at 127 Ounces with 2.5 L capacity.") == set()


def test_one_accidental_code_shaped_hit_does_not_withhold_a_normal_spec_clause():
    text = "The model DQG has a 5 mm lumen and a maximum flow rate 3 L/min."
    assert specs._shifted_font_words(text) == {"and"}
    diagnostics: dict = {}
    found = specs.extract_parameters(text, diagnostics=diagnostics)
    assert ("5", "mm") in [(item.value, item.unit) for item in found]
    assert ("3", "L/min") in [(item.value, item.unit) for item in found]
    assert diagnostics["excluded_unreadable"] == 0


def test_ordinary_english_technical_clauses_and_codes_remain_readable():
    for text, expected in (
        ("The catheter has a tip diameter of 0.035 in and is rated to 1200 psi.", ("1200", "psi")),
        ("Charger DC24V/2.0A 29.4V /2.0A 24 VDC / 2 A.", ("29.4", "V")),
        ("Product Code JKA; needle gauges 21G, 23G, 25G; ISO 13485 applies.", ("23", "ga")),
        ("The subject device measures SpO2 from 70 % to 100 % and pulse rate 30 bpm to 250 bpm.",
         ("70", "%")),
    ):
        diagnostics: dict = {}
        found = specs.extract_parameters(text, diagnostics=diagnostics)
        assert expected in [(item.value, item.unit) for item in found]
        assert diagnostics["excluded_unreadable"] == 0
