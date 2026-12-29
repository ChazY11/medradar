"""Phase III source audit (2026-12-29): OpenAlex backlog was starved by the 14-day overlap.

Free tier ~100 requests/day, 8 queries/day. A 14-day overlap = 112 requests, so each run spent its
whole budget on already-covered days, hit 429 before reaching the watermark day, and the merged
watermark (max of completed scope watermarks) never moved past 2026-12-09 (991 consecutive failures).
Fix: WINDOW_OVERLAP_DAYS=2 and plan() puts days at/after the watermark first.
"""
from collections import Counter
from datetime import date
from types import SimpleNamespace

from medradar.radar.adapters import openalex as oa


def _days(scopes):
    return [s.scope_id.split(":")[2] for s in scopes]


def test_overlap_is_two_days_not_fourteen():
    assert oa.WINDOW_OVERLAP_DAYS == 2


def test_plan_puts_watermark_day_and_later_first(monkeypatch):
    monkeypatch.setattr(oa, "utc_today", lambda: date(2026, 12, 29))
    adapter = oa.OpenAlexAdapter(taxonomy=None)
    scopes = adapter.plan(SimpleNamespace(watermark="2026-12-20"))
    days = _days(scopes)
    # start = watermark - 2 days = 2026-12-18, end = 2026-12-29
    expected = {f"2026-12-{d:02d}" for d in range(18, 30)}
    assert set(days) == expected
    assert days[0] == "2026-12-20"
    assert days[-1] == "2026-12-19"
    counts = Counter(days)
    assert set(counts.values()) == {len(oa.QUERIES)}
    # watermarked days come before the overlap days
    first_overlap = days.index("2026-12-18")
    assert all(d >= "2026-12-20" for d in days[:first_overlap])
    assert all(d < "2026-12-20" for d in days[first_overlap:])
