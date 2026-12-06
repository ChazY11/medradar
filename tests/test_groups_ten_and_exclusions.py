"""`LIKE '%BIOMET%'` is not the word "Biomet".

Round 219, measured on the production register. `groups.py` aggregated each group with SQL LIKE patterns,
and LIKE patterns match substrings:

    %BIOMET%    133,864 devices across 24 names
        24 names includes: BIOMETRICS LIMITED (52), PRECISION BIOMETRICS INC (50),
                           IMAGING BIOMETRICS (16), Bruin Biometrics (6), MEDASENSE BIOMETRICS (3)
        the real Zimmer Biomet total, word-matched:  133,737
        difference: 127 - exactly those five companies

    %BARD%      would catch LOMBARD MEDICAL LIMITED (668 devices)

    %GE MEDICAL% would catch Highridge Medical (20,974) and EMERGE MEDICAL (1,561) - "Highrid[ge Medical]"

So a pattern that names a company can silently include three others, and the page then reports a number no
entity set supports. `entity_excludes` exists to state the near-misses outright rather than leaving them to
be discovered by whoever notices the total is wrong.

The same round found the docstring stale in the opposite direction: it listed J&J as `20 / 41,012` while the
code - which gained `%MENTOR%` after the table was written - answers `21 / 42,430`. The difference is
`MENTOR TEXAS L.P.` at 1,418 devices.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.groups import GROUPS, Group, by_key  # noqa: E402


def test_all_ten_groups_are_defined():
    assert len(GROUPS) == 10
    english = {g.english for g in GROUPS}
    for name in ("Medtronic", "Abbott", "Johnson & Johnson", "GE HealthCare",
                 "Siemens Healthineers", "Stryker", "Becton Dickinson", "Baxter",
                 "Boston Scientific", "Zimmer Biomet"):
        assert name in english, name


def test_a_group_that_needs_exclusions_declares_them():
    """Zimmer Biomet, Becton Dickinson and GE HealthCare all have a near-miss that LIKE would swallow."""
    by_english = {g.english: g for g in GROUPS}
    assert "%BIOMETRICS%" in by_english["Zimmer Biomet"].entity_excludes
    assert "%LOMBARD%" in by_english["Becton Dickinson"].entity_excludes
    assert "%BARDY%" in by_english["Becton Dickinson"].entity_excludes
    assert "%HIGHRIDGE%" in by_english["GE HealthCare"].entity_excludes
    assert "%EMERGE%" in by_english["GE HealthCare"].entity_excludes


def test_a_bare_family_word_must_come_with_its_exclusion():
    """`%BIOMET%` alone catches BIOMETRICS. Using the bare word is allowed - not excluding is not.

    The first version of this test simply banned the bare word and failed on Zimmer Biomet, whose
    `%BIOMET%` is correct *because* the group also excludes `%BIOMETRICS%`. A rule that forbids the
    workable solution is a rule about style, not about truth.
    """
    for group in GROUPS:
        bare = {p.strip("%") for p in group.entity_patterns}
        if "BIOMET" in bare:
            assert "%BIOMETRICS%" in group.entity_excludes, group.english
        if "BARD" in bare:
            assert "%LOMBARD%" in group.entity_excludes, group.english


def test_the_group_lookup_answers_english_chinese_and_label():
    assert by_key("Medtronic") is not None
    assert by_key("美敦力") is not None
    assert by_key("Zimmer Biomet") is not None
    assert by_key("捷迈邦美") is not None
    assert by_key("nonexistent") is None


def test_excludes_are_never_given_without_patterns():
    """An exclusion with nothing to exclude from is a table entry that has rotted."""
    for group in GROUPS:
        if group.entity_excludes:
            assert group.entity_patterns, group.english
