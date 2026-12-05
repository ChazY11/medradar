"""The pagination guard must fire before openFDA refuses the request.

Why this test exists
--------------------
`openfda_maude` sat at **580 consecutive failures** from 2026-11-24 with `watermark: null` and
`last_success: null`. The ledger row said `sync_checkpoint: scope=window, cursor=25974`, and the
guard was `if skip >= self.max_rows`. With `MAX_ROWS_PER_SCOPE` at 40,000, `25974 >= 40000` is
False, so the guard never fired, every resume re-sent `skip=25974`, and openFDA answered
`400 Bad Request: "Skip value must 25000 or less."` (measured 2026-12-05: skip=25000 -> 200,
skip=25001 -> 400).

The guard being *set past the limit it guards* is the defect, and it is invisible to any test that
only checks "a normal page fetches fine". These tests pin both directions:

* a cursor past the cap returns an empty page **without touching the network**, which is what
  ends the scope and lets the next cycle open a fresh window;
* a cursor inside the cap still fetches, so the guard cannot be "fixed" by never fetching.

The fake fetcher raises on any call, so "the network was not used" is proven rather than assumed.
"""

from __future__ import annotations

import pytest

from medradar.radar.adapter import CollectContext
from medradar.radar.adapters.maude import MAX_ROWS_PER_SCOPE, MaudeAdapter
from medradar.radar.records import Scope

#: openFDA's own ceiling, measured: `skip=25001` answers 400 with
#: `"Skip value must 25000 or less."` The cap has to stay under it.
OPENFDA_SKIP_CEILING = 25_000


class _ExplodingFetcher:
    """Any call is a failure: the guard branch is supposed to be pure."""

    def __init__(self) -> None:
        self.calls = 0

    def get_json(self, *args, **kwargs):
        self.calls += 1
        raise AssertionError(
            "fetch_page reached the network at cursor=%r; the guard should have returned first"
            % (kwargs.get("params", {}).get("skip"),))


class _CannedFetcher:
    """A legal but empty page: `meta.results.total = 0`, no rows.

    No rows means `_record` is never exercised, so this test cannot fail for a reason that belongs
    to record construction. What it proves is exactly one thing: a cursor inside the cap reaches
    the network with the right `skip`.
    """

    def __init__(self) -> None:
        self.calls = 0
        self.last_skip = None

    def get_json(self, *args, **kwargs):
        self.calls += 1
        self.last_skip = kwargs.get("params", {}).get("skip")
        return {"meta": {"results": {"total": 0}}, "results": []}


def _adapter(**kwargs) -> MaudeAdapter:
    # product_codes is passed explicitly so the adapter never needs a taxonomy to be constructed.
    return MaudeAdapter(None, product_codes=["BZK"], **kwargs)


def _context(fetcher) -> CollectContext:
    return CollectContext(fetcher=fetcher, ledger=None, watermark=None)


def test_cap_sits_under_the_openfda_ceiling():
    """The whole defect in one assertion: a cap above the ceiling can never fire."""
    assert MAX_ROWS_PER_SCOPE < OPENFDA_SKIP_CEILING, (
        "MAX_ROWS_PER_SCOPE=%d is at or past openFDA's skip ceiling %d; the 'resume next cycle' "
        "guard can never fire and every attempt will spend a 400"
        % (MAX_ROWS_PER_SCOPE, OPENFDA_SKIP_CEILING))


def test_the_stored_cursor_now_ends_the_scope_without_a_request():
    """The exact cursor the ledger holds: 25,974. No request may be made."""
    fetcher = _ExplodingFetcher()
    adapter = _adapter()
    page = adapter.fetch_page(_context(fetcher), Scope("window"), "25974")

    assert fetcher.calls == 0, "the guard must return before touching the network"
    assert page.records == []
    assert page.next_cursor is None, (
        "next_cursor=None is what tells the engine the scope is done and the next cycle should "
        "open a fresh window instead of resuming a dead cursor")
    assert "row cap" in (page.note or "")


def test_a_cursor_inside_the_cap_still_fetches():
    """The guard must not be 'satisfied' by never fetching anything.

    Only the call is asserted: whether the canned rows survive `_record` is that method's own
    business and is covered elsewhere. What matters here is that a legal cursor reaches the
    network with the right skip, so the guard cannot be passed by refusing all work.
    """
    fetcher = _CannedFetcher()
    adapter = _adapter()
    page = adapter.fetch_page(_context(fetcher), Scope("window"), "0")

    assert fetcher.calls == 1, "a cursor inside the cap must still fetch"
    assert fetcher.last_skip == 0
    assert page is not None


@pytest.mark.parametrize("cursor", [OPENFDA_SKIP_CEILING - 1, OPENFDA_SKIP_CEILING,
                                    OPENFDA_SKIP_CEILING + 1, 3_000_000])
def test_every_cursor_at_or_past_the_ceiling_stops(cursor):
    """openFDA refuses anything above the ceiling, so the adapter must stop at or before it."""
    fetcher = _ExplodingFetcher()
    adapter = _adapter()
    page = adapter.fetch_page(_context(fetcher), Scope("window"), str(cursor))
    assert fetcher.calls == 0
    assert page.next_cursor is None
