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

并记（2026-12-19 修正夹具的源名）：本文件原先用 `uspto_patents` / `news_mdo` 两个**已退役的子源名**，
而 `events_status.summarise()` 自 #1376 起把它们并回父步骤 `patents` / `news`（`LEGACY_SOURCE_ALIASES`）——
于是报停的名字变了，本文件 3 个测试全红，规则本身一个字都没变。下面统一用当前账本写的名字，
并新增一条测试钉住「退役名并回父步骤」这件事本身。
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
    rows = [_row("patents", 16.2)]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={"patents": 24})
    assert report["stale"] == []
    assert report["thresholds"]["patents"] == 48.0


def test_without_a_declared_cadence_the_flat_threshold_still_applies():
    rows = [_row("unknown_source", 16.2)]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={})
    assert report["stale"] == ["unknown_source"]
    assert report["thresholds"]["unknown_source"] == 6.0


def test_a_daily_source_past_two_cycles_is_stalled():
    rows = [_row("patents", 49.0)]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={"patents": 24})
    assert report["stale"] == ["patents"]


def test_a_never_succeeded_source_is_always_reported():
    rows = [{"source": "news", "at": None, "ok": False, "stored": 0, "updated": 0}]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={"news": 24})
    assert report["stale"] == ["news"]


def test_a_retired_sub_source_name_is_reported_under_its_parent_step():
    """#1376 起账本记父步骤（`patents`），旧行仍写着 `uspto_patents`。两者必须并成一个源，
    否则一个健康的扫描会被读成「退役源停摆」。"""
    rows = [_row("patents", 2.0),
            {"source": "uspto_patents", "at": _now().isoformat(),
             "ok": True, "stored": 1, "updated": 0}]
    report = summarise(rows, now=_now(), max_age_hours=6, cadences={"patents": 24})
    assert report["stale"] == []
    assert set(report["sources"]) == {"patents"}, report["sources"]
    assert report["sources"]["patents"]["runs"] == 2
