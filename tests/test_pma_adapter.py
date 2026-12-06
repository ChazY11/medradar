"""The PMA adapter must shard by year and stop before openFDA's skip wall.

Why this file exists
--------------------
`openfda_pma` is the fourth adapter that pages, and the third whose ceiling is openFDA's 25,000
(K-2). Two of the previous three were found by reading a journal months after they wedged, so the
bounds are pinned here instead:

* a cursor past `MAX_SKIP` returns an empty page **without touching the network** - the fake
  fetcher raises on any call, so "no request was made" is proven;
* a normal page carries a real `next_cursor` and a record whose id holds both the PMA number and
  the supplement, because `official_url` reads the number from before the colon and a supplement
  without it would link to the parent filing instead of the change.

The year shard is the mechanism that makes the ceiling unreachable in practice: measured annual
totals are 2,169 (2015), 2,503 (2020), 2,230 (2024). The guard exists for the case where a shard is
not what we think it is.
"""

from __future__ import annotations

import pytest

from medradar.radar.adapter import CollectContext
from medradar.radar.adapters.pma import MAX_SKIP, PmaAdapter
from medradar.radar.records import Scope


class _ExplodingFetcher:
    def __init__(self) -> None:
        self.calls = 0

    def get_json(self, *args, **kwargs):
        self.calls += 1
        raise AssertionError("fetch_page reached the network at cursor=%r"
                             % (kwargs.get("params", {}).get("skip"),))


class _CannedFetcher:
    def __init__(self, rows, total):
        self.calls = 0
        self.last_params = None
        self._rows = rows
        self._total = total

    def get_json(self, *args, **kwargs):
        self.calls += 1
        self.last_params = kwargs.get("params", {})
        return {"meta": {"results": {"total": self._total}}, "results": self._rows}


def _ctx(fetcher):
    return CollectContext(fetcher=fetcher, ledger=None, watermark=None)


def _row(**overrides):
    base = {
        "pma_number": "P030036", "supplement_number": "S163",
        "applicant": "Medtronic", "trade_name": "SelectSecure Lead",
        "generic_name": "LEAD, PACEMAKER", "product_code": "DXY",
        "decision_date": "2026-11-20", "decision_code": "APPR",
        "advisory_committee_description": "Cardiovascular",
        "openfda": {"device_class": ["3"], "regulation_number": ["870.3800"]},
    }
    base.update(overrides)
    return base


def test_the_cap_sits_under_the_openfda_ceiling():
    assert MAX_SKIP < 25_000, "openFDA answers 400 above 25,000 skips (K-2)"


def test_a_cursor_past_the_cap_ends_the_scope_without_a_request():
    fetcher = _ExplodingFetcher()
    page = PmaAdapter(None).fetch_page(_ctx(fetcher), Scope("year:2025"), str(MAX_SKIP + 1000))
    assert fetcher.calls == 0, "the guard must return before touching the network"
    assert page.records == []
    assert page.next_cursor is None
    assert "skip cap" in (page.note or "")


def test_a_normal_page_asks_for_one_year():
    fetcher = _CannedFetcher([_row()], 5000)
    page = PmaAdapter(None).fetch_page(_ctx(fetcher), Scope("year:2026"), "0")
    assert fetcher.calls == 1
    assert "20260101" in fetcher.last_params["search"]
    assert "20261231" in fetcher.last_params["search"]
    assert len(page.records) == 1


def test_a_full_page_offers_the_next_cursor():
    """Only a full page can be evidence that more rows exist - a short page is the end."""
    adapter = PmaAdapter(None, page_size=2)
    fetcher = _CannedFetcher([_row(), _row(supplement_number="S164")], 5000)
    page = adapter.fetch_page(_ctx(fetcher), Scope("year:2026"), "0")
    assert page.next_cursor == "2"


def test_a_short_page_ends_the_year():
    fetcher = _CannedFetcher([_row()], 5000)   # 1 row, page_size 999
    page = PmaAdapter(None).fetch_page(_ctx(fetcher), Scope("year:2026"), "0")
    assert page.next_cursor is None
    assert "1 of 5000" in (page.note or "")


def test_the_record_id_carries_the_supplement_so_the_link_lands_on_the_change():
    adapter = PmaAdapter(None)
    record = adapter._record(_row())
    assert record is not None
    assert record.source_record_id == "pma:P030036:S163"
    assert record.official_identifier == "P030036:S163"
    assert "pma.cfm?id=P030036" in record.url
    assert "supplement_number=S163" in record.url


def test_an_original_approval_keeps_a_plain_identifier():
    adapter = PmaAdapter(None)
    record = adapter._record(_row(supplement_number=""))
    assert record is not None
    assert record.official_identifier == "P030036"
    assert "supplement_number" not in record.url


def test_a_row_without_a_number_is_dropped_rather_than_invented():
    adapter = PmaAdapter(None)
    assert adapter._record(_row(pma_number="")) is None


def test_the_plan_is_a_short_window_not_the_whole_history():
    """Re-reading 1980 every week spends the source's goodwill on rows that cannot have changed."""
    scopes = [scope.scope_id for scope in PmaAdapter(None).plan(_ctx(None))]
    assert all(scope.startswith("year:") for scope in scopes)
    assert len(scopes) <= 2, scopes


@pytest.mark.parametrize("scope_id", ["window", "", "year:"])
def test_an_unknown_scope_is_refused(scope_id):
    with pytest.raises(ValueError):
        PmaAdapter(None).fetch_page(_ctx(_ExplodingFetcher()), Scope(scope_id), None)
