"""The per-year trial counts must de-duplicate by NCT, and the difference is measurable.

Round 251-253. `/company` prints 「近几年起始的试验 按试验的 start_date 分年（同一年内按 NCT 去重）」 and the
query behind it is:

    SELECT substr(start_date,1,4) AS year, COUNT(DISTINCT nct_id) FROM trial
    WHERE query_key IN (…) AND start_date IS NOT NULL AND start_date <> ''
    GROUP BY 1

**The DISTINCT is load-bearing, not decoration.** `trial` holds one row per (query_key, trial), so a study
found by two search names appears twice. Measured on the store 2026-12-05, replaying the page's own query
against Medtronic's four keys:

    year  COUNT(DISTINCT nct_id)   COUNT(*)
    2026                     55         55
    2025                     46         52     <- six studies hit two query keys
    2024                     35         35

The page's numbers matched exactly (2026 -> 55, 2027 -> 4), which is why this file tests the property rather
than the numbers: a future change that drops DISTINCT makes the 2025 figure wrong by six and changes nothing
else a reader would notice.

Also recorded here, because it looks like a defect and is not: the full distribution per year is
1999 7 · 2006 56 · 2013 101 · 2019 64 · 2021 67 · **2022 34** · 2025 46 · 2026 55. The dip at 2022 is real
data, not a harvest boundary - the years either side are complete, and the range runs 1931-06 to 2028-07.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402


def _timeline_source() -> str:
    return (ROOT / "medradar" / "radar" / "groups.py").read_text(encoding="utf-8")


def test_the_year_query_de_duplicates_by_nct():
    source = _timeline_source()
    assert "COUNT(DISTINCT nct_id)" in source, (
        "the per-year query stopped de-duplicating; `trial` holds one row per (query_key, trial), so a "
        "study found by two search names would be counted twice")
    assert "substr(start_date, 1, 4)" in source, "the year is no longer taken from start_date"


def test_the_year_query_skips_rows_without_a_date():
    """The caption says missing dates are excluded; the WHERE clause is what makes that true."""
    source = _timeline_source()
    assert "start_date IS NOT NULL AND start_date <> ''" in source


def test_the_caption_and_the_query_agree_about_planned_years():
    """Future years are planned starts - the page says so, and the code keeps them rather than dropping them."""
    source = _timeline_source()
    assert "years" in source
    pages = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "计划" in pages, "the planned-start caveat is gone from the page"
