"""A generic search word is not a company, so a group must not borrow its count.

Round 223. `GENERIC_QUERY_KEYS` has existed since round 196 and lists search terms that are not names:

    AMERICAN  COLLEGE  GENERAL  GROUP  MEDICAL  NATIONAL  ORTHO  SMITH  SPINAL  SURGICAL

`COLLEGE` came from "COLLEGE PARK INDUSTRIES"; the registry reports **13,919** trials for that word, of
which the fetch holds **200** because of the cap. Nothing in `groups.py` consulted the set, so a group that
carried one of these keys would print a truncated generic count as a company's trial total - and it would
look like every other number on the page.

None of the ten groups uses one today. That is the reason to add the guard, not the reason to skip it: the
day somebody adds `ORTHO` to a group, the page must be able to say what it is showing.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.groups import GROUPS, _GENERIC_QUERY_KEYS  # noqa: E402
from medradar.radar.trials import GENERIC_QUERY_KEYS  # noqa: E402


def test_the_two_lists_are_the_same_object():
    """groups.py imports the set rather than copying it, so they cannot drift."""
    assert _GENERIC_QUERY_KEYS is GENERIC_QUERY_KEYS


def test_no_group_searches_on_a_generic_word():
    offenders = [(g.english, key) for g in GROUPS for key in g.query_keys
                 if key in _GENERIC_QUERY_KEYS]
    assert offenders == [], offenders


def test_the_generic_set_still_contains_the_word_that_caused_it():
    """`COLLEGE` is the case that motivated round 196; losing it would reopen the hole."""
    assert "COLLEGE" in GENERIC_QUERY_KEYS
    assert "ORTHO" in GENERIC_QUERY_KEYS


def test_every_group_query_key_is_uppercase():
    """The flag compares against a frozenset of uppercase words; a lowercase key would slip past it."""
    for group in GROUPS:
        for key in group.query_keys:
            assert key == key.upper(), (group.english, key)
