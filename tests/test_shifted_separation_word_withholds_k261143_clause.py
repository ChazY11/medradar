"""The +3 shifted-font lexicon must recall 'separation' so K261143's mixed m/z clause is withheld."""
from __future__ import annotations

from medradar.radar import specs


CAESAR3_WHY = "garbled text: +3 shifted-font words"

# Real effective K261143 measurand clause (control characters from the PDF encodings kept as data).
K261143_MZ_SHIFTED_CLAUSE = (
    "daratumumab, elotuzumab, isatuximab, and belantamab, ZLWK\x03DQ\x03P\x12]\x03"
    "VHSDUDWLRQ\x03RI\x03\x01÷ 19.6-44.5 m/z between the therapeutic monoclonal antibody "
    "and the endogenous monoclonal protein."
)


def test_real_k261143_mz_clause_recalls_with_and_separation():
    assert specs._caesar3_font_words(K261143_MZ_SHIFTED_CLAUSE) == ["with", "separation"]
    assert specs._unreadable_clause_reason(K261143_MZ_SHIFTED_CLAUSE) == CAESAR3_WHY


def test_real_k261143_mz_value_is_withheld_as_unreadable_not_published():
    diagnostics: dict = {}
    assert specs.extract_parameters(K261143_MZ_SHIFTED_CLAUSE, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1
    assert diagnostics["rejected"] == 0
    assert diagnostics["excluded_statistics"] == 0
    assert diagnostics["excluded_boilerplate"] == 0
    assert {item["why"] for item in diagnostics["unreadable_examples"]} == {CAESAR3_WHY}


def test_single_recalled_separation_token_is_still_below_the_two_word_threshold():
    assert specs._caesar3_font_words("VHSDUDWLRQ only") == ["separation"]
    assert specs._unreadable_clause_reason("VHSDUDWLRQ only") == ""


def test_plain_readable_separation_text_and_mm_spec_are_unaffected():
    clause = "The separation between electrodes is 10 mm."
    assert specs._caesar3_font_words(clause) == []
    assert specs._unreadable_clause_reason(clause) == ""
    diagnostics: dict = {}
    found = specs.extract_parameters(clause, diagnostics=diagnostics)
    assert [(p.value, p.unit, p.quantity) for p in found] == [("10", "mm", "length")]
    assert diagnostics["excluded_unreadable"] == 0


def test_extra_word_is_scoped_to_caesar3_not_the_shared_shift29_lexicon():
    assert "separation" in specs._CAESAR3_EXTRA_WORDS
    assert "separation" not in specs._SHIFTED_FONT_WORDS
