"""An exact company-name match must not be a shell.

Round 209, measured on the box 2026-12-05 through `/company?q=`:

    abbott   ->  ABBOTT            14 devices   (exact)
             vs  ABBOTT VASCULAR INC.  1,876 devices

A reader asks about a company and lands on an empty registration, because the register holds the group's
name as its own legal entity with almost nothing under it. Exact-first is right when the candidates are
comparable; it is wrong when the exact name is a *prefix* of a much larger legal name, because that is the
same company spelled shorter.

The rule, and its bounds, measured across the whole store: 12,344 names have an exact match, and **28**
are a prefix of a containment match at least twice their size. It leaves generic words alone on purpose -
`solutions`, `medtech` and `tek corporation` have bigger containment matches (6,303 / 19,857 / 10,028)
that do not *begin* with the exact name, so they keep the exact row. Widening those would answer
"Aligned Medical Solutions" for a search on "solutions".

This tests the rule itself, not the page: `_company_data` continues into papers, trials and patents, and a
fake store good enough for those would be testing the fake.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import _prefix_extends  # noqa: E402


def test_a_shell_exact_match_yields_to_its_prefix_extension():
    # (name, devices) of the exact row, then of the biggest containment row
    assert _prefix_extends("ABBOTT", 14, "ABBOTT VASCULAR INC.", 1876) is True
    assert _prefix_extends("BIOMET", 27, "Biomet Orthopedics, LLC", 42132) is True
    assert _prefix_extends("STERIS", 25, "STERIS CORPORATION", 12015) is True


def test_a_generic_word_keeps_its_exact_row():
    """`solutions` must not become `Aligned Medical Solutions` - the bigger name does not start with it."""
    assert _prefix_extends("SOLUTIONS", 6, "Aligned Medical Solutions", 6303) is False
    assert _prefix_extends("MEDTECH", 265, "CG MedTech Co.,Ltd.", 19857) is False
    assert _prefix_extends("Tek Corporation", 1, "3M UNITEK CORPORATION", 10028) is False


def test_the_rule_needs_a_real_size_gap():
    """A prefix extension only wins when the bigger entity is more than twice the size."""
    assert _prefix_extends("ACME", 100, "ACME DEVICES INC.", 150) is False
    assert _prefix_extends("ACME", 100, "ACME DEVICES INC.", 201) is True


def test_a_comma_after_the_exact_name_still_counts():
    """`Baxter` -> `Baxter, Inc.` is the same company spelled with punctuation."""
    assert _prefix_extends("Baxter", 5, "Baxter, Inc.", 500) is True


def test_the_identical_name_never_counts_as_an_extension():
    assert _prefix_extends("ACME", 10, "ACME", 1000) is False
    assert _prefix_extends("", 10, "ACME", 1000) is False
