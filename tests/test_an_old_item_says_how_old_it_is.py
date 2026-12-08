r"""An item that is not this day's news says how old it is.

Founder criterion: 「了解**昨天**发生了哪些重要变化」.

Round 382. Measured 2026-12-06: the brief titled 「每日情报 · 2026-12-06」 carried items published on 2026-11-22
(fourteen days earlier), 2026-11-30, 2026-12-01 and 2026-12-04 - and **nothing on the page said so**. The published
time was in small grey text next to the link; a reader skimming for yesterday read a fortnight-old notice as
yesterday's.

**Two shapes of timestamp have to survive.** openFDA gives `2026-12-04`; an RSS feed gives
`Wed, 02 Dec 2026 15:59:00 -0500`. Parsing only the first left eleven of fourteen rows with no date at all, so the
page could not have judged age even if it had wanted to - which is why the parser is its own function with its own
test.

`_STALE_DAYS = 2` is the threshold: a Friday item in a Monday brief is a weekend, and that is ordinary. Beyond that,
the row says 「这条不是 2026-12-06 的——它发布于 14 天前」.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(published_raw: str) -> dict:
    return {"kind": "approval", "title": "T", "summary": "S", "importance": 4,
            "sources": [{"name": "S", "url": "u"}], "published_raw": published_raw, "also_reported_by": []}


def test_both_timestamp_shapes_parse():
    assert daily._published_date("2026-12-04") == "2026-12-04"
    assert daily._published_date("Wed, 02 Dec 2026 15:59:00 -0500") == "2026-12-02"
    assert daily._published_date("Fri, 04 Dec 2026 04:36:56 -0500") == "2026-12-04"


def test_an_unreadable_timestamp_is_none_not_a_guess():
    assert daily._published_date("") is None
    assert daily._published_date("garbage") is None
    assert daily._age_days("garbage", "2026-12-06") is None


def test_the_age_is_counted_against_the_brief_date():
    assert daily._age_days("Sat, 22 Nov 2026 10:00:00 -0500", "2026-12-06") == 14
    assert daily._age_days("2026-12-04", "2026-12-06") == 2
    assert daily._age_days("2026-12-06", "2026-12-06") == 0


def test_a_fourteen_day_old_item_says_so():
    html = daily._item(_item("Sat, 22 Nov 2026 10:00:00 -0500"), "2026-12-06")
    assert "这条不是 2026-12-06 的" in html
    assert "14 天前" in html


def test_a_weekend_gap_is_not_flagged():
    """A Friday item in a Monday brief is ordinary; flagging it would train the reader to ignore the flag."""
    html = daily._item(_item("Fri, 04 Dec 2026 04:36:56 -0500"), "2026-12-06")
    assert "这条不是" in html and "2 天前" in html
    ordinary = daily._item(_item("2026-12-05"), "2026-12-06")
    assert "这条不是" not in ordinary


def test_todays_item_carries_no_age_notice():
    html = daily._item(_item("2026-12-06"), "2026-12-06")
    assert "这条不是" not in html


def test_the_page_passes_the_date_through():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    # Round 440 added the page's history as a third argument and round 470 a fourth; the date must still travel.
    assert any(call in source for call in ("_item(i, date, _history, _shown_duns)", "_item(i, date, _history)",
                                           "_item(i, date)")), \
        "the caller must hand the brief date to _item"
