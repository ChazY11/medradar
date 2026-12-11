"""A source with a 24-hour cadence cannot be "stalled" at 16 hours.

Measured 2026-12-11 (round 301): `events_status.py --max-age-hours 6` reported

    news_mdo（最后成功 16.2 小时前）、uspto_patents（最后成功 16.2 小时前）
    已停摆（成功过，但超过阈值没再成功）

while `source_state.cadence_hours` says **24** for `uspto_patents`. Both sources had just
run once in the window and were simply *not due yet*: the check was measuring the difference
between cadences, not a fault. That is the same shape as the dataset table, where a static
archive and a nightly file cannot share one staleness window.

The rule now: threshold = max(--max-age-hours, 2 x that source's own cadence), which is the
same "two missed cycles" rule `data_inventory` already uses on the same host.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tools.ops.events_status import summarise


def _now() -> datetime:
    return datetime(2026, 12, 11, 20, 0, tzinfo=timezone.utc)


def _row(source: str, hours_ago: float, *, ok: bool = True) -> dict:
    at = _now() - timedelta(hours=hours_ago)
    return {"source": source, "at": at.isoformat(), "ok": ok, "stored": 1, "updated": 0}


def test_a_daily_source_is_not_stalled_at_sixteen_hours():
    rows = [_row("uspto_patents", 16.2)]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={"uspto_patents": 24})
    assert report["stale"] == []
    assert report["thresholds"]["uspto_patents"] == 48.0


def test_without_a_declared_cadence_the_flat_threshold_still_applies():
    rows = [_row("unknown_source", 16.2)]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={})
    assert report["stale"] == ["unknown_source"]
    assert report["thresholds"]["unknown_source"] == 6.0


def test_a_daily_source_past_two_cycles_is_stalled():
    rows = [_row("uspto_patents", 49.0)]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={"uspto_patents": 24})
    assert report["stale"] == ["uspto_patents"]


def test_a_never_succeeded_source_is_always_reported():
    rows = [{"source": "news_mdo", "at": None, "ok": False, "stored": 0, "updated": 0}]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={"news_mdo": 24})
    assert report["stale"] == ["news_mdo"]
