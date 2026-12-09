r"""On a quiet day the brief must be short, and the number that says it is must be a route.

Round 503. Measured 2026-12-09 on the live pages:

    2026-12-08   37 条（往期  8）  15,512 字 · 26 屏
    2026-12-09   35 条（往期 33）  14,616 字 · 25 屏

A day with **two** new items rendered twenty-five phone screens, because the collector's feeds had barely moved overnight
and 33 of the 35 rows were yesterday's. The brief said so - 「10 条标了 4 分及以上的重要变化，其中 1 条是新的」 - and the
sentence stopped there. `?only=important` existed and gave **3 screens**, but it answers a different question (what
mattered, not what is new), and nothing on the page pointed at it from that number.

Founder rule 8: 「没有新情报的日子，允许内容很少的简报；可信度永远高于数量」. The criterion is ten minutes, and twenty-five
screens is nine.

`?only=new` keeps exactly the rows the repeat line already counts. Same arithmetic as the important filter: the folded
number is `len(items) - len(fresh)`, so a reader adding what is shown to what is hidden gets the day's total.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily, pages  # noqa: E402


def test_the_route_is_accepted():
    """`pages.py` used to pass any `only` other than `important` through as empty."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'only if only in ("important", "new") else ""' in source


def test_the_filter_keeps_only_the_new_rows():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    body = source[source.index('elif only == "new" and items:'):]
    body = body[:body.index("hollow = [item for item in items")]
    assert 'item for item in items if not item.get("repeat_of")' in body
    assert "len(items) - len(fresh)" in body, "what is hidden must be what was removed"


def test_the_note_adds_up():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    body = source[source.index('elif only == "new" and items:'):]
    body = body[:body.index("hollow = [item for item in items")]
    # The link back to the full day must name the same total the two halves do.
    assert "len(fresh) + folded_new" in body


def test_a_day_with_no_new_rows_says_so_rather_than_rendering_an_empty_list():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    body = source[source.index('elif only == "new" and items:'):]
    body = body[:body.index("hollow = [item for item in items")]
    assert "今天没有新条目" in body


def test_the_note_is_wired_into_the_listing():
    """An assigned-but-unused string renders nothing - the exact failure mode of a half-applied edit.

    Round 547 gave the list an `id` so the client-side filter can find it. The assertion is written against the two
    halves separately rather than one exact string, because the id is an implementation detail of the filter and this
    test is about the note being concatenated at all.
    """
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "_folded_note + '<ol class=\"daily-list\"" in source
    assert 'id="daily-list"' in source, "the client filter needs to find the list"
    assert '_folded_note = ""' in source, "initialised for the unfiltered case too"


def test_the_new_count_is_a_link():
    """Round 504. **A count with no door.** Round 503 added ?only=new; the next read of the live page still said
    「其中 2 条是新的」 with nothing to click.
    """
    items = [{"title": "a", "importance": 5, "kind": "merger"},
             {"title": "b", "importance": 4, "kind": "merger"},
             {"title": "c", "importance": 4, "kind": "merger", "repeat_of": "2026-12-06"}]
    html = daily._important_note(items, date="2026-12-09")
    assert "/daily/2026-12-09?only=new" in html
    assert "条是新的</a>" in html


def test_without_a_date_it_says_the_number_and_stops():
    """A caller with no date cannot build the route, so it must not invent one."""
    items = [{"title": "a", "importance": 5, "kind": "merger"}]
    html = daily._important_note(items)
    assert "?only=new" not in html
    assert "条是新的" in html


def test_a_quiet_day_points_at_the_tracking_block():
    """Round 512. Measured 2026-12-09: the front page opened with 「4 条…都是往期已经报过的，没有新的」 - true, and a
    dead end. Directly below it 「这几天一直在变的公司」 showed ABBOTT on a five-day run. The two did not refer to each
    other, so a reader with ten minutes was told there was nothing and left to scroll.
    """
    items = [{"title": "a", "importance": 4, "kind": "merger", "repeat_of": "2026-12-06"}]
    text = daily._important_note(items, date="2026-12-09")
    assert "这几天一直在变的公司" in text
    assert "今天没有新的" in text


def test_without_a_date_the_pointer_is_not_invented():
    """A caller with no date cannot name the block safely, so it says only what it knows."""
    items = [{"title": "a", "importance": 4, "kind": "merger", "repeat_of": "2026-12-06"}]
    text = daily._important_note(items)
    assert "这几天一直在变的公司" not in text
