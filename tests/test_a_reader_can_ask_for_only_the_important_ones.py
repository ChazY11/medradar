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


def test_the_two_pages_do_not_use_the_same_words_for_different_sets():
    """Round 453. 「4 条标了 4 分及以上」 on the full page and 「2 条…」 on the filtered one are both true.

    Full page: every important item, repeats included. Filtered page: the page has just removed the repeats. A reader
    comparing the two sees 4 then 2 and cannot tell whether something changed or whether the question did. So the
    filtered page says 「今天新出现的」 and names what was folded.
    """
    payload = {"date": "2026-12-08", "counts": {"items": 5, "linked_to_register": 2, "repeats": 2}, "sources": [],
               "items": [_item(0, 4), _item(1, 4), _item(2, 2),
                         {"event_id": "r1", "kind": "merger", "importance": 4, "repeat_of": "2026-12-01",
                          "title": "往期一", "summary": ""},
                         {"event_id": "r2", "kind": "merger", "importance": 4, "repeat_of": "2026-12-02",
                          "title": "往期二", "summary": ""}]}
    filtered = _text(daily.page("2026-12-08", payload, dates=["2026-12-08"], only="important"))
    full = _text(daily.page("2026-12-08", payload, dates=["2026-12-08"]))
    assert "今天新出现" in filtered
    assert "今天新出现" not in full
    assert "已折叠在下面" in filtered


def test_repeats_at_four_are_folded_not_shown():
    """Round 452. Measured 2026-12-08: 2 of the 4 items at 4/5 were repeats already reported on 12-06 and 12-07.

    A reader who asked for only the important things got half a page of yesterday's. The repeats are folded into one
    sentence: the fact that they were important is kept, the rows are not.
    """
    payload = {"date": "2026-12-08", "counts": {"items": 5, "linked_to_register": 2, "repeats": 2},
               "sources": [], "items": [
                   _item(0, 4), _item(1, 4), _item(2, 2),
                   {"event_id": "r1", "kind": "merger", "importance": 4, "repeat_of": "2026-12-01",
                    "title": "往期一", "summary": ""},
                   {"event_id": "r2", "kind": "merger", "importance": 4, "repeat_of": "2026-12-02",
                    "title": "往期二", "summary": ""},
               ]}
    text = _text(daily.page("2026-12-08", payload, dates=["2026-12-08"], only="important"))
    assert text.count("并购与交易") == 2, "only the fresh important rows are rendered"
    assert "另有 2 条往期报过的" in text


def test_the_numbers_add_up():
    """Round 452b. The first version counted the folded rows as hidden AND named them, so 4 removed items read as 6."""
    payload = {"date": "2026-12-08", "counts": {"items": 5, "linked_to_register": 2, "repeats": 2},
               "sources": [], "items": [
                   _item(0, 4), _item(1, 4), _item(2, 2),
                   {"event_id": "r1", "kind": "merger", "importance": 4, "repeat_of": "2026-12-01",
                    "title": "往期一", "summary": ""},
                   {"event_id": "r2", "kind": "merger", "importance": 4, "repeat_of": "2026-12-02",
                    "title": "往期二", "summary": ""},
               ]}
    text = _text(daily.page("2026-12-08", payload, dates=["2026-12-08"], only="important"))
    rendered = text.count("并购与交易")
    hidden = int(re.findall(r"其余 (\d+) 条已隐藏", text)[0])
    folded = int(re.findall(r"另有 (\d+) 条往期报过的也标了", text)[0])
    assert rendered + hidden + folded == 5


def test_a_filter_that_would_empty_the_page_does_not_apply():
    """「今天没有重要的」 is a claim that needs the evidence visible.

    Round 565c. **This assertion used 「其余」 as a proxy for "the filter hid rows", and that word means two things.**
    A row-level sentence about repeats said 「其余 N 条是往期」 and tripped it, even though no filter note was printed
    and the payload was exactly as requested. The proxy is now the filter bar's own wording; the page-side sentence
    was changed to 「另有」 so one word no longer carries two facts.
    """
    payload = _payload(((i, 2) for i in range(6)))
    only = _text(daily.page("2026-12-08", payload, dates=["2026-12-08"], only="important"))
    assert only.count("并购与交易") == 6
    assert "已按视图筛选" not in only
    assert "其余" not in only, "neither the filter note nor a row sentence may say 其余"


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
    # Round 503: `new` is a second filter on the same route, so the guard is a membership test now.
    assert 'only if only in ("important", "new") else ""' in source
    # The cache key carries the filter, or a filtered page would be served to a reader who asked for the full one.
    assert 'cached(f"daily:{date}:{only}"' in source


def test_a_day_whose_important_items_are_all_repeats_still_filters():
    """Round 537. Measured 2026-12-09: ?only=important returned **33 rows** - the unfiltered page.

    Today's two 4/5 items are both repeats, so resh was empty and the items = fresh assignment never ran, because
    it sat inside if fresh:. A reader who asked for the important ones got the whole day, and the page said nothing
    about having ignored the request.

    The folded rows ARE the answer to that question - they are what cleared the threshold - so they are what the page
    keeps.
    """
    from medradar.radar import daily as _daily
    payload = {"items": [
        {"title": "A", "summary": "a", "kind": "merger", "importance": 4,
         "repeat_of": "2026-12-06", "published_raw": "2026-12-08"},
        {"title": "B", "summary": "b", "kind": "approval", "importance": 4,
         "repeat_of": "2026-12-04", "published_raw": "2026-12-08"},
        {"title": "C", "summary": "c", "kind": "trial", "importance": 2, "published_raw": "2026-12-09"},
        {"title": "D", "summary": "d", "kind": "other", "importance": 1, "published_raw": "2026-12-09"},
    ], "counts": {"items": 4, "linked_to_register": 0}}
    html = _daily.page("2026-12-09", payload, dates=["2026-12-09"], only="important")
    assert html.count("class=\"daily-item") == 2, html.count("class=\"daily-item")


def test_the_branch_is_reachable_in_the_source():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "elif folded:" in source
    assert "items = folded" in source
