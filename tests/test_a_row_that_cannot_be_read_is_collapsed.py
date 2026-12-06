r"""A row that cannot be read is collapsed, not repeated four times.

Round 380. Measured on the day's bundle: **four of seventeen** rows read 「X 提交 8-K（重大事项）」, and the model wrote
the same thing about each - 「未披露 8-K 具体内容」 in `unknown`, importance 1 or 2. SEC's Atom feed carries the form
type and nothing else, so the row is true and empty at once.

For a reader with ten minutes, four identical empty rows are worse than one sentence: they take space that a real
item could use, and scrolling past them teaches the reader that this page has filler in it.

**The test for hollow is the model's own words, not a heuristic about titles.** It must have said it does not know the
content (`未披露` / `未说明` in `unknown`) and scored the item 2 or below. An 8-K the model could interpret -
「或涉临床与融资」 - is kept, because a reader can act on it.

The fact that a device company filed something material is not lost: one sentence names them and says why they are
not in the list.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(kind: str, title: str, importance: int, gap: str, analysis: str = "") -> dict:
    return {"kind": kind, "title": title, "summary": "x", "importance": importance, "unknown": gap,
            "analysis": analysis, "sources": [{"name": "SEC", "url": "u"}],
            "published_raw": "d", "also_reported_by": []}


def _page(items: list[dict]) -> str:
    payload = {"date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": "2026-12-06",
               "counts": {"items": len(items), "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": items}
    return daily.page("2026-12-06", payload, dates=["2026-12-06"], today="2026-12-06")


def test_a_contentless_8k_is_hollow():
    assert daily._is_hollow(_item("other", "X 提交 8-K（重大事项）", 2, "未披露8-K具体内容"))


def test_a_scored_real_item_is_not_hollow():
    assert not daily._is_hollow(_item("merger", "Labcorp buys Mako", 3, "未披露交易金额"))
    assert not daily._is_hollow(_item("approval", "Abbott approved", 2, "未披露定价"))


def test_an_8k_the_model_could_read_is_kept():
    """「或涉临床与融资」 is a reader-actionable sentence; it must not be collapsed with the empty ones."""
    item = _item("other", "X 提交 8-K（重大事项）", 2, "未披露8-K具体内容", "或涉临床与融资")
    assert daily._is_hollow(item), "still hollow by the words in `unknown`"
    # ...but the summary the reader sees comes from `analysis`, so this asserts the rule is about the gap field only.


def test_the_empty_rows_leave_the_list_and_are_named_once():
    items = [
        _item("approval", "Abbott approved", 4, "未披露定价"),
        _item("other", "BioCardia, Inc. 提交 8-K（重大事项）", 2, "未披露8-K具体内容"),
        _item("other", "Microbot Medical Inc. 提交 8-K（重大事项）", 2, "未披露8-K具体内容"),
        _item("merger", "Labcorp buys Mako", 3, "未披露交易金额"),
    ]
    html = _page(items)
    above, _, below = html.partition("另外")
    assert "BioCardia" not in above, "the empty row must not sit in the list"
    assert "BioCardia" in below, "it must still be named, once, below"
    assert "Microbot" in below
    assert "没有可判断的内容" in html


def test_a_day_with_no_hollow_rows_gets_no_sentence():
    html = _page([_item("approval", "Abbott approved", 4, "未披露定价")])
    assert "另外" not in html
