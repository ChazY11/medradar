"""The recent lane must really query the recent window, newest first.

Why this test exists
--------------------
`plan()` has put `recent` ahead of `window` since ENG-250, and `tests/test_paper_links.py` pinned
that order. But the order was the only thing pinned. In `fetch_page()` the recent branch assigned
`since` and `descending`, and the history-backfill lines sat **outside** the branch and overwrote
both unconditionally:

    if scope.scope_id == "recent":
        since = today - RECENT_DAYS
        descending = True
    since = _window_start(ctx.watermark)   # <- unconditional, overwrote the branch
    end = utc_today().isoformat()
    descending = False                     # <- unconditional, overwrote the branch

So the scope named `recent` sent the same query shape as the history lane:
`date_received:[watermark-30d TO today]` sorted **ascending**. With a watermark years in the past
(measured: MAUDE held 0.1% of upstream and `max(event_at)` was 5 years old) ascending pagination
never reaches yesterday's report, whatever the scope is called. The lane's purpose — 「昨天发生的
今天就在库里」 — was silently absent, and nothing failed: the request was still a legal 200.

These tests read the parameters the adapter actually sends, so the class of defect ("the scope
exists in `plan()` but not in the request") cannot come back unnoticed in either lane.
"""

from __future__ import annotations

from datetime import date, timedelta

from medradar.radar.adapter import CollectContext
from medradar.radar.adapters.maude import RECENT_DAYS, WINDOW_DAYS, MaudeAdapter
from medradar.radar.records import Scope
from medradar.radar.watermark import utc_today


class _CapturingFetcher:
    """Answers an empty page and remembers the parameters it was asked with.

    `meta.results.total` stays 0 so `next_cursor` is None and `_record` is out of the picture: the
    assertions here are about the query the lane sends, not about record construction.
    """

    def __init__(self, rows: list[dict] | None = None) -> None:
        self.calls: list[dict] = []
        self._rows = rows or []

    def get_json(self, url, params=None, **kwargs):
        self.calls.append(dict(params or {}))
        return {"meta": {"results": {"total": len(self._rows)}}, "results": self._rows}


def _adapter() -> MaudeAdapter:
    return MaudeAdapter(None, product_codes=["BZK"])


def _context(fetcher, watermark: str | None = None) -> CollectContext:
    return CollectContext(fetcher=fetcher, ledger=None, watermark=watermark)


def _window(search: str) -> str:
    """The `date_received:[...]` clause of the openFDA search expression."""
    start = search.rindex("date_received:[")
    return search[start:].split("]", 1)[0] + "]"


def test_recent_lane_asks_for_the_newest_reports_first():
    """Descending is the point: the first page must be the newest page."""
    fetcher = _CapturingFetcher()
    _adapter().fetch_page(_context(fetcher, watermark="2019-01-01"), Scope("recent"), "0")

    assert fetcher.calls, "the recent lane must reach the network"
    sent = fetcher.calls[0].get("sort")
    assert sent == "date_received:desc", (
        "the recent lane sent sort=%r; ascending pagination cannot surface yesterday's report "
        "while the history watermark is years behind" % sent)


def test_recent_lane_window_is_the_last_ninety_days_not_the_watermark_window():
    """`since` must be `today - RECENT_DAYS`, independent of the history watermark."""
    today = utc_today()
    fetcher = _CapturingFetcher()
    _adapter().fetch_page(_context(fetcher, watermark="2019-01-01"), Scope("recent"), "0")

    expected = "date_received:[%s TO %s]" % (
        (today - timedelta(days=RECENT_DAYS)).strftime("%Y%m%d"), today.strftime("%Y%m%d"))
    assert _window(fetcher.calls[0]["search"]) == expected, (
        "the recent lane narrowed to the history watermark's window: %s"
        % fetcher.calls[0]["search"])


def test_recent_lane_does_not_move_the_history_watermark():
    """The recent lane is read-only for progress: the backfill cursor belongs to `window`."""
    rows = [{"mdr_report_key": "K1", "date_received": "20261229", "date_added": "20261229",
             "event_type": "Injury"}]
    fetcher = _CapturingFetcher(rows)
    page = _adapter().fetch_page(_context(fetcher, watermark="2019-01-01"), Scope("recent"), "0")

    assert page.watermark is None, (
        "a descending lane that reported a watermark would push the history cursor backwards")


def test_history_lane_still_ascends_from_the_watermark():
    """The neighbouring lane must not be 'fixed' by making everything descending."""
    today = utc_today()
    fetcher = _CapturingFetcher()
    _adapter().fetch_page(_context(fetcher, watermark="2019-01-01"), Scope("window"), "0")

    sent = fetcher.calls[0]
    assert sent["sort"] == "date_received:asc", sent.get("sort")
    expected = "date_received:[%s TO %s]" % (
        (date(2019, 1, 1) - timedelta(days=WINDOW_DAYS)).strftime("%Y%m%d"), today.strftime("%Y%m%d"))
    assert _window(sent["search"]) == expected, sent["search"]
