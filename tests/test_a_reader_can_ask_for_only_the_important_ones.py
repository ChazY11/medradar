r"""A reader with ten minutes sometimes wants only the ten minutes' worth.

Round 451. Measured 2026-12-08: the brief held 35 items, of which **2** reached 4/5, at positions 1 and 23. The page
already said so at the top - round 433 put the count and the positions there, round 435 made them clickable, round 437
carried the ones past the cut as headlines. But acting on it still meant scrolling past everything else on `/daily`.

`?only=important` is the **same list with the rest removed**: no reordering, no second judgement, no new number that
could disagree with the one in the verdict.

Two things are asserted because they are where this could go wrong:

* **the page says it is filtered.** A day that looks quiet because the reader hid 33 items must not be
  indistinguishable from a day that was quiet. The sentence carries the hidden count and a link back to the full list.
* **a filter that would empty the page does not apply.** If nothing reaches 4/5 the reader gets the whole brief, not
  a blank page - 「今天没有重要的」 is a claim the page can only make by showing the evidence.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402

_BRIEF = {"date": "2026-12-08", "counts": {"items": 8, "linked_to_register": 3, "repeats": 0}, "sources": []}


def _item(index: int, importance: int):
    return {"event_id": "e%02d" % index, "kind": "merger", "importance": importance,
            "title": "标题 %d" % index, "summary": ""}


def _payload(importance=((0, 4), (1, 2), (2, 2), (3, 2), (4, 2), (5, 2), (6, 2), (7, 4))):
    brief = dict(_BRIEF)
    brief["items"] = [_item(i, imp) for i, imp in importance]
    return brief


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_the_filter_keeps_only_the_important_ones():
    full = _text(daily.page("2026-12-08", _payload(), dates=["2026-12-08"]))
    only = _text(daily.page("2026-12-08", _payload(), dates=["2026-12-08"], only="important"))
    assert full.count("并购与交易") == 8
    assert only.count("并购与交易") == 2


def test_a_filtered_page_says_how_many_it_hid():
    only = _text(daily.page("2026-12-08", _payload(), dates=["2026-12-08"], only="important"))
    assert "只看重要变化" in only
    assert "6" in re.findall(r"其余 (\d+) 条已隐藏", only)[0]


def test_a_filtered_page_links_back_to_the_full_one():
    html = daily.page("2026-12-08", _payload(), dates=["2026-12-08"], only="important")
    assert 'href="/daily/2026-12-08"' in html


def test_a_filter_that_would_empty_the_page_does_not_apply():
    """「今天没有重要的」 is a claim that needs the evidence visible."""
    payload = _payload(((i, 2) for i in range(6)))
    only = _text(daily.page("2026-12-08", payload, dates=["2026-12-08"], only="important"))
    assert only.count("并购与交易") == 6
    assert "其余" not in only


def test_an_unknown_filter_value_changes_nothing():
    full = _text(daily.page("2026-12-08", _payload(), dates=["2026-12-08"]))
    other = _text(daily.page("2026-12-08", _payload(), dates=["2026-12-08"], only="whatever"))
    assert full == other


def test_the_index_offers_the_entry_point():
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "?only=important" in source


def test_the_route_accepts_and_validates_it():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert 'only: str = Query("", max_length=16)' in source
    assert 'only=only if only == "important" else ""' in source
    # The cache key carries the filter, or a filtered page would be served to a reader who asked for the full one.
    assert 'cached(f"daily:{date}:{only}"' in source
