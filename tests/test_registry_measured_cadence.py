"""第 213 轮：新鲜窗用**该源实测的发布节拍**，不再用扫描周期；样本不足单列 UNMEASURED。

试算依据（`docs/radar/FRESHNESS_DRYRUN_212.md`，tc 2026-12-09）：

    固定 72h 冤枉了 4 个源：health_canada（85 天节拍、6 天前有数据）、news_devicetalks、
    openfda_recall、sec_edgar；而 5 个真问题（nih 72 天 / maude 60 天 / 510k 10 天 /
    pma 12 天 / patents 91 天）换窗口后照样超期。

关键区别：`source_state.cadence_hours` 是**我们多久扫一次**，不是**上游多久出一条**。
两者差一个数量级时，用它判新鲜必然误报。
"""
from __future__ import annotations

from pathlib import Path
import importlib.util

ROOT = Path(__file__).resolve().parents[1]


def _registry():
    spec = importlib.util.spec_from_file_location("source_registry", ROOT / "tools" / "ops" / "source_registry.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _row(**kwargs):
    base = {"observations_total": 10, "consecutive_failures": 0, "cadence_hours": 24,
            "last_success_check_at": "2026-12-09T00:00:00+00:00"}
    base.update(kwargs)
    return base


def test_a_weekly_source_that_published_six_days_ago_is_operational():
    """health_canada 的真实形状：85 天节拍、6 天前有数据 → 不该判 DEGRADED。"""
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=6 * 24, expected_gap_days=85, distinct_dates=3)
    assert state == "OPERATIONAL", why
    assert "节拍" in why, "依据里要写出节拍，否则读者不知道为什么算新鲜"


def test_a_daily_source_sixty_days_stale_is_degraded():
    """maude 的真实形状：1 天节拍、60 天没新数据 → 必须 DEGRADED。"""
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=60 * 24, expected_gap_days=1, distinct_dates=10)
    assert state == "DEGRADED", why


def test_too_few_dates_is_unmeasured_not_healthy_and_not_broken():
    """1–2 个日期的源算不出节拍：既不能算健康，也不能算坏。"""
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=89 * 24, expected_gap_days=0, distinct_dates=2)
    assert state == "UNMEASURED", why
    assert "3 个日期" in why, "要给出下一步动作，而不只是贴一个状态"


def test_the_window_is_the_measured_gap_not_the_scan_cadence():
    """同一个源、同样的距今天数，只要节拍不同，判定就该不同。"""
    module = _registry()
    daily, _ = module.classify(_row(cadence_hours=24), produced_events=True,
                               event_age_hours=20 * 24, expected_gap_days=1, distinct_dates=50)
    monthly, _ = module.classify(_row(cadence_hours=24), produced_events=True,
                                 event_age_hours=20 * 24, expected_gap_days=30, distinct_dates=8)
    assert daily == "DEGRADED" and monthly == "OPERATIONAL"
