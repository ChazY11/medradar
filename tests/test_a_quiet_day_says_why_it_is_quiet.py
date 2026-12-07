r"""A quiet day says why it is quiet.

Round 382. After adding the per-row age notice, the page for 2026-12-06 carried **thirteen** rows all flagged
「这条不是 2026-12-06 的」 - because 2026-12-06 is a **Sunday** and all four feeds stop at Friday:

    MedTech Dive        newest item    Fri 04 Dec
    openFDA 510(k)      newest decision 2026-11-22   (the feed itself lags two weeks)
    ClinicalTrials      nothing since 2026-12-05
    SEC EDGAR           nothing new at the weekend

Thirteen warnings stacked on a page do not read as "the sources are quiet"; they read as "this product is broken".
The founder's rule is 没有新情报的日子，允许内容很少的简报；可信度永远高于数量 - and credibility here means saying which
of the two it is.

The explanation goes once, at the top, in the same breath as the count:

    2026-12-06 是周日。四个源的新内容都停在最近一个工作日——行业不在周末发布公告，所以这一天没有「昨天的新事」可报。
    下面这些是这一周还没报过的，最新的一条发布于 2 天前；每一条都标了它自己有多旧。

The per-row flags stay, because they are what a reader checks the claim against.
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
    return {"kind": "approval", "title": "T", "summary": "S", "importance": 4,
            "sources": [{"name": "S", "url": "u"}], "published_raw": published_raw, "also_reported_by": []}


def _page(date: str, items: list[dict]) -> str:
    payload = {"date": date, "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": date,
               "counts": {"items": len(items), "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": items}
    return daily.page(date, payload, dates=[date], today=date)


def test_a_sunday_with_only_friday_content_says_it_is_the_weekend():
    html = _page("2026-12-06", [_item("Fri, 04 Dec 2026 04:36:56 -0500")])
    assert "是周日" in html
    assert "行业不在周末发布公告" in html


def test_a_saturday_says_so_too():
    """A Saturday whose newest content is two days old - a one-day gap is ordinary and stays silent."""
    html = _page("2026-12-05", [_item("Wed, 02 Dec 2026 15:59:00 -0500")])
    assert "是周六" in html


def test_a_saturday_with_friday_content_stays_silent():
    """One day is not a gap; flagging it would train the reader to ignore the flag."""
    html = _page("2026-12-05", [_item("Fri, 04 Dec 2026 04:36:56 -0500")])
    assert "是周六" not in html


def test_a_weekday_with_only_old_content_says_it_is_backlog():
    """2026-12-08 is a Tuesday; if everything on it is a week old, that is backlog, not a weekend.

    Round 423 corrected the subject: this test used to pin 「没有真正的新事」, which was true about the calendar and
    false about the industry - the same brief held nineteen items the reader had never seen. It now pins the sentence
    that says which of the two it is (「当天发布」) and counts what is still worth reading.
    """
    html = _page("2026-12-08", [_item("2026-11-30")])
    assert "当天发布" in html
    assert "没有真正的新事" not in html, "that wording told the reader to stop"
    assert "还没报过的" in html


def test_a_fresh_day_carries_neither_note():
    html = _page("2026-12-07", [_item("2026-12-07")])
    assert "是周日" not in html and "是周六" not in html
    assert "没有真正的新事" not in html


def test_the_note_sits_outside_the_verdict_paragraph():
    """A `<div>` inside a `<p>` is invalid and browsers reparent it, which moves the note into the wrong place."""
    html = _page("2026-12-06", [_item("Fri, 04 Dec 2026 04:36:56 -0500")])
    verdict = re.search(r'<p class="verdict">(.*?)</p>', html, re.S)
    assert verdict is not None
    assert "是周日" not in verdict.group(1), "the note must follow the paragraph, not sit inside it"
