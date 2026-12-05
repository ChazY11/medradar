"""Four numbers that give every 「0 个批文」 its meaning, and none of them had been checked.

Round 299, the fifth of six figures round 296 found unchecked. The page says:

    批文只覆盖了注册表里 1,704 / 12,537 家法人（20,112 行 / 5,634 个批文号）

**14% coverage is the sentence that turns a zero from 「none」 into 「outside the slice」**, so if any of those
four drifted, every zero on the page would start meaning something else. Measured on the box 2026-12-05:

    covered_labelers        1,704  1,704
    all_labelers           12,537 12,537
    premarket_rows         20,112 20,112
    premarket_submissions   5,634  5,634

    basis_check   116 checks, 0 disagreements      (was 112)
    first_party_audit  10 pages, bare identifiers 0

These are **global** figures - identical on all ten pages - so the check runs once, on the first page that
renders them, rather than ten times under ten group names. A check that repeats an identical fact ten times
makes the totals look bigger without covering anything more.

The store side counts the two tables directly (`udi_premarket` rows, distinct submissions, distinct labelers;
`udi_company` rows) rather than reading `groups.clearance_coverage`, for the same reason as everything else here.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import basis_check  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="M", note="", key="美敦力", ir_url="")


def _text(coverage: dict) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": [],
        "devices": 1, "studies": 0, "reported": 0, "complete_keys": 0, "clearances": 0,
        "clearance_coverage": coverage, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980, "queries": [], "latest": []},
        "pma": {"numbers": 0, "available": True, "latest": []},
    })
    return basis_check._plain(html)


COVERAGE = {"available": True, "rows": 20112, "submissions": 5634,
            "covered": 1704, "labelers": 12537}


def test_all_four_numbers_are_read():
    parsed = basis_check._page_coverage(_text(COVERAGE))
    assert parsed == {"covered_labelers": 1704, "all_labelers": 12537,
                      "premarket_rows": 20112, "premarket_submissions": 5634}, parsed


def test_the_store_side_counts_the_tables_not_the_helper():
    """Check the executed SQL, not the docstring - the docstring names the helper it avoids trusting."""
    import ast as _ast
    import inspect

    tree = _ast.parse(inspect.getsource(basis_check._store_coverage).lstrip())
    sql = [node.value for node in _ast.walk(tree)
           if isinstance(node, _ast.Constant) and isinstance(node.value, str)
           and "SELECT" in node.value]
    assert any("udi_premarket" in statement for statement in sql), sql
    assert any("udi_company" in statement for statement in sql), sql
    assert not any("clearance_coverage" in statement for statement in sql), sql


def test_a_missing_coverage_sentence_yields_nothing_rather_than_zeros():
    """A page without the sentence must not be read as four zeros that then disagree."""
    assert basis_check._page_coverage("no coverage sentence here") == {}


def test_the_check_runs_once_not_ten_times():
    """The figures are global; ten identical rows would inflate the total without covering more."""
    source = (ROOT / "tools" / "basis_check.py").read_text(encoding="utf-8")
    assert "coverage_done" in source
    assert source.count("_store_coverage(conn)") == 1


def test_the_sentence_still_says_four_teen_percent():
    """The percentage is what gives the zeros their meaning; 1,704/12,537 is 13.6%."""
    parsed = basis_check._page_coverage(_text(COVERAGE))
    share = 100.0 * parsed["covered_labelers"] / parsed["all_labelers"]
    assert 13.0 < share < 14.0, share
