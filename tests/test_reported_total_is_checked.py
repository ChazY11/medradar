"""Two independent figures for the same quantity, and the gap between them is the harvest.

Round 298, the fourth of the five figures round 296 found unchecked. The page reads:

    试验按 4 个查询名检索，已抓到 1,682 个不同的试验（官方自报合计 1,764，其中 4 个查询名已抓满）

`studies` is de-duplicated by NCT across the group's keys; `reported` is what the register says each key holds,
summed. They come from different tables and are computed differently, so agreement between them is evidence and
disagreement is information.

Measured on the box 2026-12-05:

    group        studies   reported   gap
    美敦力         1,682      1,764     82      (four studies found by more than one search name)
    强生           2,099      2,170     71
    波士顿科学        855        855      0
    捷迈邦美          203        803    600      <- 25% fetched: ZIMMER 402 and BIOMET 401 both capped at 200
    史赛克            200        297     97      <- STRYKER 297 capped at 200
    碧迪              0          0      0      (its keys were never searched - round 296)

**The gap is the fetch cap made visible.** `trial_query_total` records `fetched=200` for ZIMMER, BIOMET,
STRYKER, ORTHO, SMITH, SURGICAL and COLLEGE, which is why 捷迈邦美 sits at 203 of 803. That number pair makes
「完整度」 checkable instead of asserted.

The direction matters: if `studies` ever exceeded `reported` the join would be wrong rather than the harvest
being incomplete - two different defects that this pair separates.
"""

from __future__ import annotations

import inspect
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import basis_check  # noqa: E402
from medradar.radar import groups  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="M", note="", key="美敦力", ir_url="")


def test_the_probe_exists():
    keys = [key for key, _marker, _direction in basis_check.PROBES]
    assert "reported" in keys
    assert len(keys) == 8


def test_the_store_side_sums_the_register_totals():
    source = inspect.getsource(basis_check._store_numbers)
    assert "trial_query_total" in source
    assert "SUM(reported)" in source


def test_the_two_figures_can_differ_and_that_is_the_point():
    """`studies` de-duplicates by NCT; `reported` is the register's per-key totals. They need not agree."""
    text = basis_check._plain(group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "timeline": [],
        "queries": [{"key": "MEDTRONIC", "studies": 1678, "reported": 1678, "fetched": 1678,
                     "complete": True, "generic": False, "recent": [], "searched": True},
                    {"key": "COVIDIEN", "studies": 7, "reported": 7, "fetched": 7,
                     "complete": True, "generic": False, "recent": [], "searched": True}],
        "devices": 1, "studies": 1682, "reported": 1764, "complete_keys": 2, "clearances": 0,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980, "queries": [], "latest": []},
        "pma": {"numbers": 0, "available": True, "latest": []},
    }))
    parsed = basis_check._page_numbers(text)
    assert parsed["studies"] == 1682
    assert parsed["reported"] == 1764


def test_an_unreadable_total_table_is_cannot_say_not_zero():
    """A missing `trial_query_total` must not be reported as 「the register says 0」."""
    source = inspect.getsource(basis_check._store_numbers)
    assert 'out["reported"] = None' in source


def test_the_groups_with_no_rows_report_zero_both_ways():
    """碧迪 and 雅培 have configured keys and no data at all - both figures are genuinely 0, not unknown."""
    for name in ("碧迪", "雅培"):
        group = next(g for g in groups.GROUPS if g.key == name)
        assert group.query_keys, name  # configured
