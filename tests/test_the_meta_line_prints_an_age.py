r"""The meta line prints the age, and the raw timestamp stays one hover away.

Round 387, 20-round page-performance block, mobile round three. Measured 2026-12-07 on `/daily`, per item:

    第 1 条 · 共 281 字      分析判断 59 · 还不知道的 21 · 重要性 79
    第 2 条 · 共 442 字      分析判断 55 · 还不知道的 19 · 关联档案 38 · 档案读数 70 · 重要性 79
    第 3 条 · 共 396 字      分析判断 61 · 还不知道的 22 · 关联档案 27 · 档案读数 41 · 重要性 79

**The meta line was the second-largest block of every item — 79 characters.** It printed the feed's own timestamp,
`Sat, 02 Dec 2026 13:02:14 -0500`: 31 characters of seconds and timezone that answer no question a reader has. The
question is 「这条有多旧」, and the answer is four characters.

So the line reads `披露时间 2026-12-02（5 天前）`, and the exact string moves into `title` on the same element -
**nothing is hidden, it is one hover away**, and a screen reader still gets the visible text.

**An unparseable date falls back to the raw text**, not to a guess: `garbage` prints `garbage`. A wrong age is worse
than an ugly one - and the row already carries its own 「这条不是 X 的」 notice when it is stale, so the two numbers
have to agree.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(published_raw: str) -> dict:
    return {"kind": "merger", "title": "T", "summary": "S", "importance": 4,
            "sources": [{"name": "S", "url": "u"}],
            "published_raw": published_raw, "also_reported_by": []}


def test_the_feed_timestamp_becomes_an_age():
    assert daily._published_label("Sat, 02 Dec 2026 13:02:14 -0500", "2026-12-07") == "2026-12-02（5 天前）"


def test_a_same_day_item_says_so():
    assert "当天" in daily._published_label("2026-12-07", "2026-12-07")


def test_an_unreadable_date_falls_back_to_the_raw_text_not_a_guess():
    assert daily._published_label("garbage", "2026-12-07") == "garbage"
    assert daily._published_label("", "2026-12-07") == "来源未给"


def test_without_a_brief_date_it_prints_the_iso_date_alone():
    assert daily._published_label("Sat, 02 Dec 2026 13:02:14 -0500") == "2026-12-02"


def test_the_rendered_meta_line_is_shorter_than_it_was():
    """79 characters was the second-largest block of every item."""
    html = daily._item(_item("Sat, 02 Dec 2026 13:02:14 -0500"), "2026-12-07")
    visible = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()
    meta = visible[visible.index("披露时间"):]
    assert "2026-12-02（5 天前）" in meta
    assert "13:02:14" not in meta, "seconds and timezone are noise on this line"


def test_the_raw_timestamp_survives_in_the_title_attribute():
    """Nothing is hidden - it is one hover away."""
    html = daily._item(_item("Sat, 02 Dec 2026 13:02:14 -0500"), "2026-12-07")
    assert 'title="Sat, 02 Dec 2026 13:02:14 -0500"' in html


def test_the_age_agrees_with_the_stale_notice():
    """Two numbers on the same row must not disagree."""
    html = daily._item(_item("Sat, 02 Dec 2026 13:02:14 -0500"), "2026-12-07")
    assert "发布于 5 天前" in html
    assert "（5 天前）" in html
