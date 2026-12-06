"""A group nobody can reach by its common name exists only in code.

Round 220, measured by running the branch's `by_key` on the box: `by_key("J&J")` and `by_key("BD")` both
returned `None` - the two abbreviations a person is most likely to type for Johnson & Johnson and Becton
Dickinson - while `by_key("Johnson & Johnson")` and `by_key("Becton Dickinson")` worked. The lookup only
consulted `key`, `label` and `english`, and none of those is what a reader types.

`Group.aliases` carries the rest: tickers (MDT, BSX, SYK, ZBH, BDX, ABT, BAX, GEHC, JNJ, SYK), acquired
brands that are still what people say (Covidien, DePuy, Ethicon, Bard, CareFusion, Hill-Rom, Guidant,
Howmedica, Biomet, St. Jude), and the short Chinese forms (波科, 邦美, 西门子).
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.groups import GROUPS, by_key  # noqa: E402


def test_the_two_abbreviations_that_failed_round_220_now_resolve():
    assert by_key("J&J") is not None
    assert by_key("BD") is not None
    assert by_key("J&J").english == "Johnson & Johnson"
    assert by_key("BD").english == "Becton Dickinson"


def test_every_group_has_at_least_one_alias_beyond_its_three_names():
    for group in GROUPS:
        assert group.aliases, (
            "%s has no alias - a reader typing its ticker or a Chinese short form gets nothing"
            % group.english)


def test_tickers_resolve_to_the_right_group():
    expected = {
        "MDT": "Medtronic", "BSX": "Boston Scientific", "SYK": "Stryker",
        "ZBH": "Zimmer Biomet", "BDX": "Becton Dickinson", "ABT": "Abbott",
        "BAX": "Baxter", "GEHC": "GE HealthCare",
    }
    for ticker, english in expected.items():
        found = by_key(ticker)
        assert found is not None and found.english == english, ticker


def test_an_acquired_brand_still_reaches_its_owner():
    """People say "Covidien" and "DePuy" long after the acquisition."""
    for brand, english in (("Covidien", "Medtronic"), ("DePuy", "Johnson & Johnson"),
                           ("Ethicon", "Johnson & Johnson"), ("Bard", "Becton Dickinson"),
                           ("Hill-Rom", "Baxter"), ("Howmedica", "Stryker"),
                           ("Biomet", "Zimmer Biomet"), ("Guidant", "Boston Scientific")):
        found = by_key(brand)
        assert found is not None and found.english == english, brand


def test_an_unknown_name_is_still_unknown():
    for text in ("nonexistent", "", "   ", "医疗器械"):
        assert by_key(text) is None, text
