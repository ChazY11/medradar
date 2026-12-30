"""Localized corruption inside mixed/readable clauses must withhold their numeric hits."""
from __future__ import annotations

import pytest

from medradar.radar import specs


INVERTED_WHY = "garbled text: inverted punctuation mojibake"
CAESAR3_WHY = "garbled text: +3 shifted-font words"
BRACE_WHY = "garbled text: encoded brace fragments"

# Real effective K260230 clauses. Only the displayed digits differ; the corrupted tail is repeated.
K260230_CLAUSES = (
    "1.067mA @500 ¡ Interrupted:",
    "1.054mA @500 ¡ Dense -Disperse:",
    "1.0505mA @500 ¡ SDZ -III:",
    "0.764mA @500 ¡ Interrupted:",
    "0.757mA @500 ¡ raise different questions of safety or effectiveness compared to the",
)

# Real effective K262080 clause (the page caps clauses at 400 chars). It mixes readable mm values
# with two +3 Caesar-shifted occurrences of ZLWK -> with and a corrupted ȝP fragment.
K262080_MIXED_ENCODED = (
    "0.27 mm) sizes 0.1 mm to 0.6 mm and pixel spacing 0.1 mm to 0.6 mm o Ground truth data from "
    "Synchrotron Radiation Phase - Contrast Imaging (SR - 3&, ZLWK ȝP resolution derived from same "
    "21 cochleae cochleae with voxel sizes 0.1 mm to 0.6 mm and pixel spacing 0.1 mm to 0.6 mm o "
    "Ground truth data from Synchrotron Radiation Phase - Contrast Imaging (SR - 3&, ZLWK ȝP "
    "resolution derived from same 26 co"
)

# Real effective K263602 clause: readable plate-length prefix, then a brace/bracket-substituted tail.
K263602_MIXED_BRACES = (
    "The Arthrex Distal Radius System is a family of implantable titanium plates and screws "
    "contoured and in left and right configurations, ranging in length from 25 mm to 166 mm and "
    "( µ } Z o } l ] v P v v } v r o } l ] v P Z } o X d Z Á } o ] U ( µ o o Ç } ] o o Ç Z U "
    "v u Ç o } l ] v P } v } v r locking."
)


@pytest.mark.parametrize("clause", K260230_CLAUSES)
def test_real_k260230_inverted_punctuation_mojibake_withholds_each_ma_value(clause: str):
    assert specs._unreadable_clause_reason(clause) == INVERTED_WHY
    diagnostics: dict = {}
    assert specs.extract_parameters(clause, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 1


def test_real_k262080_mixed_caesar_encoded_clause_withholds_its_three_mm_values():
    assert specs._caesar3_font_words(K262080_MIXED_ENCODED) == ["with", "with"]
    assert specs._unreadable_clause_reason(K262080_MIXED_ENCODED) == CAESAR3_WHY
    diagnostics: dict = {}
    assert specs.extract_parameters(K262080_MIXED_ENCODED, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 3


@pytest.mark.parametrize("clause", ("DQG", "ZLWK resolution", "A single ZLWK token is not enough"))
def test_single_caesar3_recalled_token_is_not_withheld(clause: str):
    assert specs._unreadable_clause_reason(clause) == ""


def test_real_k263602_mixed_brace_encoded_suffix_withholds_25_and_166_mm():
    assert K263602_MIXED_BRACES.count("}") == 10
    assert specs._unreadable_clause_reason(K263602_MIXED_BRACES) == BRACE_WHY
    diagnostics: dict = {}
    assert specs.extract_parameters(K263602_MIXED_BRACES, diagnostics=diagnostics) == []
    assert diagnostics["excluded_unreadable"] == 2


def test_ordinary_single_brace_labels_stay_readable():
    # Real accepted K260354 labels and the readable K263602 brace typo in the neighbouring clause.
    assert specs._unreadable_clause_reason("44cm { Height:") == ""
    assert specs._unreadable_clause_reason("46.5cm { Depth:") == ""
    assert specs._unreadable_clause_reason(
        "The Arthrex Low Profile Screws {2.5mm and larger, solid) are intended to be used as "
        "stand-alone bone screws, or in a plate- screw system for internal bone fixation."
    ) == ""
    assert specs.extract_parameters("44cm { Height:").__len__() == 1
