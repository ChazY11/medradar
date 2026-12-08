r"""The count of important items belongs beside the count of items.

Round 433. The brief's order is fixed by a founder directive - 「优先呈现大型并购、关键技术授权、新型医疗器械审批、
重大临床结果和重要监管变化」 - and `KIND_ORDER` implements it as merger 0, licensing 1, approval 2, clearance 2,
clinical 3, regulatory 4, trial 5, other 6.

That order is right and is not changed here. What it costs was measured 2026-12-08: the brief held **six** items at
4/5, three of them unreported, at positions **1, 15 and 23** - the 15th and 23rd behind thirteen routine 2-3/5
clearances. A reader with ten minutes meets one merger and a wall of device clearances, and never learns that J&J
launched a surgical robot or that CGM Medicare coverage narrowed.

So `_important_note` puts the count and the positions in the opening sentence. A reader can then jump; a reader who
reads in order loses nothing they had before.

Three shapes, and the third is the honesty one: a brief whose items carry **no** scores says **nothing**, because
「nothing was scored」 and 「nothing important happened」 are different statements (round 424's rule, same number).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(kind: str = "clearance", importance: int | None = 2, repeat: str | None = None):
    return {"kind": kind, "importance": importance, "repeat_of": repeat, "title": "x"}


def _text(items) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._important_note(items))).strip()


def test_it_counts_the_important_items_and_names_where_the_new_ones_are():
    items = [_item("merger", 4)] + [_item() for _ in range(12)] + [_item("regulatory", 4)]
    out = _text(items)
    assert "2" in out and "4 分及以上" in out
    assert "在第 1、14 位" in out


def test_a_repeat_at_four_does_not_earn_a_jump_hint():
    """Measured 2026-12-08: three of the six 4/5 items were repeats. A reader who jumps to one has read it."""
    items = [_item("merger", 4, "2026-12-01")]
    out = _text(items)
    assert "往期已经报过的" in out
    assert "在第" not in out


def test_nothing_says_nothing_when_no_item_reaches_the_threshold():
    assert _text([_item("clearance", 2) for _ in range(5)]) == ""


def test_an_unscored_brief_says_nothing_at_all():
    """An unscored brief is an unknown, and an unknown must not be dressed as 「nothing important」."""
    assert _text([_item("clearance", None) for _ in range(5)]) == ""


def test_the_front_page_and_daily_use_the_same_function():
    """Two pages, one rule - the same shape as `cold_lane_notes`."""
    daily_src = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    pages_src = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert daily_src.count("def _important_note(") == 1
    # Round 435b: the front page renders `items[:limit]`, so it also passes how many are on the page - otherwise the
    # note links to anchors that page never emitted.
    # Round 495: the front page filters repeats out of items, so it hands over the visible rows plus the repeats at
    # the threshold - otherwise it reports the filtered count as the total.
    assert "_daily._important_note(_landing_important(items, payload), shown=limit, date=dates[0])" in pages_src
    assert "def _landing_important(" in pages_src


def test_the_order_is_not_touched():
    """The directive is kind-first; this round only adds a count. A sort here would contradict it silently."""
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    body = source[source.index("def _important_note("):]
    body = body[: body.index("\ndef ", 10)]
    assert ".sort(" not in body
    assert "sorted(" not in body
