"""A group total is counted over the rows, not over the items.

Round 262. The deployed release fixed this as round 74 and I left the fix out when the ten groups were
written, which put the double-count back. Measured on the production store 2026-12-05:

    trials      sum of per-query-key DISTINCT   1,764
                union of the same rows          1,682      <- 82 studies found by two search names
    clearances  sum of per-DUNS DISTINCT          270
                union of the same rows            268      <- 2 submissions filed under two labelers

The per-item numbers in the tables are each correct; their **total** was not. A study matched by two search
names is one study; a submission filed under two labelers is one submission.

The deployed release's own docstring states the rule and the numbers it was found with - J&J printed 2,170
trials and 90 clearances where the union holds 2,099 and 85 - and the branch now reproduces exactly those
two: **2,099 / 85**.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402


def test_summary_does_not_sum_the_per_item_counts():
    """`sum(item["studies"] ...)` is the bug; the union query is the fix.

    Checked on the assignment form, not on the bare expression - the docstring comment in `summary` quotes
    the wrong one to explain why it is wrong, and a substring search cannot tell code from prose.
    """
    source = inspect.getsource(groups.summary)
    assert '"studies": sum(' not in source, (
        "summary is adding up per-key distinct counts again - that double-counts studies two search "
        "names both found")
    assert '"clearances": sum(' not in source
    assert 'union["studies"]' in source
    assert 'union["clearances"]' in source


def test_union_totals_exists_and_counts_distinct():
    assert hasattr(groups, "_union_totals")
    source = inspect.getsource(groups._union_totals)
    assert "COUNT(DISTINCT nct_id)" in source
    assert "COUNT(DISTINCT submission_number)" in source
    assert "IN ({marks})" in source, "the union query is no longer a set membership test"


def test_entities_carry_their_duns():
    """The clearance union needs identities; the same name can be several DUNS."""
    source = inspect.getsource(groups._entities)
    assert "labeler_duns" in source
    assert '"duns"' in source


def test_the_docstring_keeps_the_numbers_it_was_found_with():
    """A rule justified by abstractions gets deleted by whoever finds it inconvenient."""
    doc = groups._union_totals.__doc__ or ""
    for number in ("1,764", "1,682", "270", "268"):
        assert number in doc, number
