"""The timeline is the only quantity sliced by year, and a drift in it cannot show up anywhere else.

Round 297, closing one of the five figures round 296 found uncovered. The per-year counts matter more than the
other four because the page marks future years as 「计划」 on the strength of them - a shifted year turns a plan
into an event.

Measured on the box 2026-12-05 after wiring it:

    basis_check   103 checks, 0 disagreements      (was 63; the timeline adds 40 rows)
    first_party_audit  10 pages, bare identifiers 0

    美敦力  trials 2027  4   4      <- planned year, included
            trials 2026 55  55
            trials 2025 46  46
            trials 2021 67  67
            trials 2020 63  63

**The first version of `_page_years` silently dropped every planned year.** A planned cell renders as
`<b>4</b><span>2027（计划）年</span>`, and the pattern `(\\d{4})\\s*年` does not match `2027（计划）年` because the
parenthetical sits between the year and 年. Measured: a three-cell timeline yielded 2026 and 2025 and lost 2027.

That is the worst possible row to lose, because 「计划」 is exactly the label a reader has to trust and exactly
the one no other check covers. The pattern allows the parenthetical now, and a test pins it.

The store side is its own SQL - `GROUP BY substr(start_date,1,4)` with `COUNT(DISTINCT nct_id)` - rather than a
call to `groups._timeline`, for the reason this whole tool exists: a check that shares the page's code shares
its mistakes. The `DISTINCT` is load-bearing and already had a test of its own
(`test_trial_years_de_duplicate_by_nct`), because `COUNT(*)` disagrees with it by one study per duplicated row.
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


def _text(timeline: list[dict]) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}], "queries": [], "timeline": timeline,
        "devices": 1, "studies": 105, "reported": 0, "complete_keys": 0, "clearances": 0,
        "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980, "queries": [], "latest": []},
        "pma": {"numbers": 0, "available": True, "latest": []},
    })
    return basis_check._plain(html)


def test_a_planned_year_is_not_silently_skipped():
    """`2027（计划）年` must parse; it is the label a reader most needs to trust."""
    years = basis_check._page_years(_text([{"year": "2027", "trials": 4},
                                           {"year": "2026", "trials": 55}]))
    assert years.get("2027") == 4, years
    assert years.get("2026") == 55, years


def test_every_cell_of_the_timeline_is_read():
    timeline = [{"year": str(2020 + i), "trials": i + 1} for i in range(8)]
    years = basis_check._page_years(_text(timeline))
    assert len(years) == 8, years


def test_the_store_side_de_duplicates_by_nct():
    """`COUNT(*)` and `COUNT(DISTINCT nct_id)` disagree by one study per duplicated row."""
    source = (ROOT / "tools" / "basis_check.py").read_text(encoding="utf-8")
    assert "GROUP BY y ORDER BY y DESC" in source
    assert "COUNT(DISTINCT nct_id)" in source


def test_the_window_comes_from_the_model_not_a_literal():
    source = (ROOT / "tools" / "basis_check.py").read_text(encoding="utf-8")
    assert "TIMELINE_YEARS" in source, "the check has its own copy of the window again"


def test_a_year_only_on_the_page_is_not_compared():
    """The page may show a year the store's window excludes; skipping is right, inventing is not."""
    years = basis_check._page_years("55 2026 年 9 1999 年")
    assert years == {"2026": 55, "1999": 9}
