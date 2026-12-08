r"""The verdict said three things mattered and the page carried one.

Round 437. Measured 2026-12-08: `/` renders `items[:5]`, and the three new items at 4/5 sat at positions **1, 15 and
23** of 35. So a reader who opens the front page, reads 「3 条标了 4 分及以上的重要变化」 and stops - which is exactly
what a reader with ten minutes does - was told that two of them exist and never saw them.

Round 435 fixed the same defect for links: telling a reader the number of a thing you are not showing them is not a
feature. This is the content half of that fix.

`_beyond_the_cut` renders those items as headlines with their judgement and a link to the full row. No card, no
summary, no sources - the page stays small because the point is that they can be **read** here, not that `/`
repeats `/daily`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(event_id: str, importance: int = 4, kind: str = "regulatory",
          repeat: str | None = None, analysis: str = "为什么值得看"):
    return {"event_id": event_id, "kind": kind, "importance": importance, "repeat_of": repeat,
            "title": "标题" + event_id[:3], "analysis": analysis, "summary": "s", "entity_name": "X"}


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_an_important_item_past_the_cut_is_shown_as_a_headline():
    items = [_item("aaa111")] + [_item("r%02d" % i, importance=2) for i in range(2, 6)] + [_item("bbb222")]
    out = _text(daily._beyond_the_cut(items, shown=5))
    assert "bbb" in out


def test_it_says_how_many_and_links_to_the_full_row():
    items = [_item("aaa111")] + [_item("r%02d" % i, importance=2) for i in range(2, 6)] + [
        _item("bbb222"), _item("ccc333")]
    html = daily._beyond_the_cut(items, shown=5)
    assert '<a href="/daily#ebbb222">' in html
    assert '<a href="/daily#eccc333">' in html
    assert "一共 <b>2</b> 条" in html


def test_it_carries_the_judgement_because_that_is_why_it_is_worth_the_minute():
    items = [_item("aaa111")] + [_item("x%d" % i, importance=2) for i in range(5)] + [_item("bbb222")]
    assert "分析判断" in daily._beyond_the_cut(items, shown=5)


def test_nothing_beyond_the_cut_means_no_block():
    """The common case on a quiet day: the page must not grow a card saying it has nothing to add."""
    items = [_item("aaa111"), _item("bbb222", importance=2)]
    assert daily._beyond_the_cut(items, shown=5) == ""


def test_a_repeat_past_the_cut_is_not_resurrected():
    """A reader already saw it yesterday; the block is for what is new."""
    items = [_item("aaa111")] + [_item("x%d" % i, importance=2) for i in range(5)] + [
        _item("bbb222", repeat="2026-12-01")]
    assert daily._beyond_the_cut(items, shown=5) == ""


def test_it_does_not_carry_the_summary_or_the_sources():
    """Those are what the full row is for; repeating them here would double the page for no new information."""
    items = [_item("aaa111")] + [_item("x%d" % i, importance=2) for i in range(5)] + [_item("bbb222")]
    html = daily._beyond_the_cut(items, shown=5)
    assert "原文" not in html


def test_the_front_page_calls_it():
    pages_src = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "_daily._beyond_the_cut(items, shown=limit)" in pages_src
