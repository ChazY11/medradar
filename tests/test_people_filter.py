"""The officials column holds two kinds of thing, and the page must only show one of them.

Why this file exists
--------------------
ClinicalTrials.gov's `overallOfficials` field is free text, and sponsors file their own departments
in the *name* column. Measured 2026-12-05 on 3,205 sponsor-name pairs: **165 are organisations,
5.1%** - but the error is not spread evenly. Of 681 sponsors, **661 have no organisation names at
all**, while twenty have almost nothing else:

    Johnson & Johnson Pharmaceutical Research &   76 names -> 74 organisations (97%)
    Janssen-Ortho Inc., Canada                    14 names -> 14 organisations (100%)

`/company` showed those rows under "the investigators these trials registered", which is the one
reading the record cannot support.

The case that broke the first attempt
-------------------------------------
"Johnson" is a real surname, so a rule that treats *any* person token as decisive let
"Johnson & Johnson Pharmaceutical Research & Development, L.L.C." through as a human being. The
order has to be: a person token wins only when there is no organisation token at all.

The case that must not be over-corrected
----------------------------------------
An investigator may sponsor their own trial, and then the name matches the sponsor because they are
the same human. `Ashley Burch` was flagged that way once; the sponsor-identity rule only counts when
the sponsor itself reads as an organisation.
"""

from __future__ import annotations

import pytest

from medradar.radar.people import looks_like_organisation, split_officials, tokens_of

#: The busiest rows from the production store, with what they actually are.
REAL = [
    ("Johnson & Johnson Pharmaceutical Research & Development, L.L.C.", True),
    ("Janssen-Ortho Inc. Clinical Trial", True),
    ("Johnson & Johnson Surgical Vision, Inc. Clinical Trial", True),
    ("Ortho Biotech Products, L.P. Clinical Trial", True),
    ("Centocor Ortho Biotech Services, L.L.C. Clinical Trial", True),
    ("Ortho-McNeil Janssen Scientific Affairs, LLC Clinical Trial", True),
    ("DePuy Synthes Products, Inc. Clinical Trial", True),
    ("Shay Bess, MD", False),
    ("Kyle Malone, MS", False),
    ("Hillary Overholser", False),
    ("Hassan Achakri", False),
    ("Rebecca Gibson", False),
    ("Jean-Charles Le Huec, Prof.", False),
    ("Scott Lee, MD", False),
    ("E. Wuelfert, Pharm.", False),
    ("Russell Schenck, PhD", False),
]


@pytest.mark.parametrize("name,expected", REAL)
def test_the_production_cases_are_classified(name, expected):
    assert bool(looks_like_organisation(name, None)) is expected


def test_a_surname_does_not_outrank_an_organisation_word():
    """The bug: "Johnson" is a person token, and it hid a pharmaceutical company."""
    assert looks_like_organisation("Johnson & Johnson Pharmaceutical Research", None)
    assert looks_like_organisation("Johnson & Johnson", None) is None   # just a surname


def test_a_degree_beats_a_weak_organisation_word():
    """"medical" and "research" appear in hospital names; "MD" settles it."""
    assert looks_like_organisation("Scott Lee, MD", None) is None
    assert looks_like_organisation("University of Washington Medical Center", None)


def test_a_self_sponsored_investigator_is_not_an_organisation():
    """An investigator may sponsor their own trial; the match is the same human on both sides."""
    assert looks_like_organisation("Ashley Burch", "Ashley Burch") is None
    # Identity only counts when the sponsor itself reads as an organisation. "Johnson & Johnson"
    # alone does not - it carries no organisation word - so it stays a person, which is correct
    # even though it looks odd; the real row is "... Pharmaceutical Research & Development, L.L.C."
    assert looks_like_organisation("Johnson & Johnson", "Johnson & Johnson") is None
    assert looks_like_organisation("Acme, L.L.C.", "Acme, L.L.C.")


def test_the_registrar_placeholder_is_caught():
    assert looks_like_organisation("Some Department Clinical Trial", None)


def test_tokens_normalise_punctuation():
    assert "inc" in tokens_of("Acme, Inc.")
    assert "llc" in tokens_of("Acme L.L.C.")
    assert tokens_of("") == []


def test_split_preserves_order_and_separates():
    rows = [{"person": name} for name, _ in REAL]
    people, organisations = split_officials(rows, None)
    assert len(people) + len(organisations) == len(REAL)
    assert len(organisations) == sum(1 for _, expected in REAL if expected)
    # order within each half is the input order
    assert [row["person"] for row in organisations] == [
        name for name, expected in REAL if expected]


def test_an_empty_name_is_not_an_organisation():
    assert looks_like_organisation("", None) is None
    assert looks_like_organisation("   ", None) is None
