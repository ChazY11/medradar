"""第 203 轮立的规则，第 213 轮换了窗口来源——测试跟着改，断言不放宽。

203 轮：OPERATIONAL 要求「最新事件落在新鲜窗内」，窗口 = `max(cadence_hours × 3, 72h)`。
213 轮：窗口改成**该源实测发布节拍** `max(实测中位间隔 × 3, 7 天)`，样本 < 3 个日期判 `UNMEASURED`。

为什么必须换：`cadence_hours` 是**我们多久扫一次**，不是**上游多久出一条**。health_canada 我们每天扫、
它 85 天才有一条，用扫描周期判它「陈旧」纯属误报。
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]


def _registry():
    spec = importlib.util.spec_from_file_location("source_registry", ROOT / "tools" / "ops" / "source_registry.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _hours_ago(hours: float) -> str:
    """A moment inside the freshness window, however long after this file was written.

    ``last_success_check_at`` is compared against the wall clock by ``classify()``, so a literal
    date in this fixture silently turns a "just succeeded" source into a stale one ten days
    later - measured 2026-12-19: six tests in this file went red on a frozen 2026-12-09 with
    the real reason printed as "最近成功 249.7 小时前，超过预期周期 24h 的两倍". The behaviour
    under test never changed; the fixture aged out. Relative timestamps pin the same behaviour
    forever.
    """
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(timespec="seconds")


def _row(**kwargs):
    base = {"observations_total": 10, "consecutive_failures": 0, "cadence_hours": 24,
            "last_success_check_at": _hours_ago(1)}
    base.update(kwargs)
    return base


def test_a_stale_only_source_cannot_be_operational():
    """核心断言不变：有事件但事件全是旧的 → 不能算运转中。"""
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=91 * 24, expected_gap_days=7, distinct_dates=200)
    assert state == "DEGRADED", f"91 天前的数据不能算运转中：{state}"
    assert "旧快照" in why or "超过" in why


def test_a_fresh_source_is_operational_and_the_reason_states_the_gap():
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=2 * 24, expected_gap_days=2, distinct_dates=30)
    assert state == "OPERATIONAL"
    assert "节拍" in why, "依据必须能复核（写明实测节拍与窗口）"


def test_without_an_event_date_it_says_so_instead_of_pretending_to_know():
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=None, expected_gap_days=2, distinct_dates=30)
    assert state == "OPERATIONAL"
    assert "未取到" in why, "取不到日期要说明，不能默默当作新鲜"


def test_the_window_no_longer_follows_the_scan_cadence():
    """同一条道、同样距今天数：节拍不同，判定必须不同——这就是 213 轮换窗口的目的。"""
    module = _registry()
    fast, _ = module.classify(_row(cadence_hours=24), produced_events=True,
                              event_age_hours=20 * 24, expected_gap_days=1, distinct_dates=50)
    slow, _ = module.classify(_row(cadence_hours=24), produced_events=True,
                              event_age_hours=20 * 24, expected_gap_days=30, distinct_dates=8)
    assert fast == "DEGRADED"
    assert slow == "OPERATIONAL"
