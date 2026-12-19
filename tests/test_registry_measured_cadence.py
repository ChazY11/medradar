"""第 213 轮：新鲜窗用**该源实测的发布节拍**，不再用扫描周期；样本不足单列 UNMEASURED。

试算依据（`docs/radar/FRESHNESS_DRYRUN_212.md`，tc 2026-12-09）：

    固定 72h 冤枉了 4 个源：health_canada（85 天节拍、6 天前有数据）、news_devicetalks、
    openfda_recall、sec_edgar；而 5 个真问题（nih 72 天 / maude 60 天 / 510k 10 天 /
    pma 12 天 / patents 91 天）换窗口后照样超期。

关键区别：`source_state.cadence_hours` 是**我们多久扫一次**，不是**上游多久出一条**。
两者差一个数量级时，用它判新鲜必然误报。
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


def test_the_window_has_one_day_of_grace_and_the_boundary_is_decided():
    """边界必须有一个确定的答案：差一天之内算新鲜，超过才算陈旧。

    起因：`openfda_recall` 节拍 1 天 → 窗口 7 天，而它最新事件恰好 7–8 天前，卡在线两侧，
    一次跑判 OPERATIONAL、下一次判 DEGRADED。**边界模糊的状态牌没有意义。**
    日期精度只到天，所以宽限一天；判定用 `>`，等于窗口算新鲜。
    """
    module = _registry()
    # 窗口 = (max(1*3, 7) + 1) * 24 = 192 小时
    inside, _ = module.classify(_row(), produced_events=True,
                                event_age_hours=192, expected_gap_days=1, distinct_dates=30)
    outside, _ = module.classify(_row(), produced_events=True,
                                 event_age_hours=192.1, expected_gap_days=1, distinct_dates=30)
    assert inside == "OPERATIONAL", "等于窗口应算新鲜（边界内含）"
    assert outside == "DEGRADED", "超过窗口一小时就该降级"


def test_the_grace_is_one_day_not_a_loose_allowance():
    """宽限只有一天：窗口 7 天→8 天，不能变成「随便几天都算新鲜」。"""
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=9 * 24, expected_gap_days=1, distinct_dates=30)
    assert state == "DEGRADED", why


def test_catching_up_with_the_upstream_beats_the_clock():
    """回归断言，数字来自 ENG-216 的真实探测：

        openfda_510k  我们 2026-11-29 · 上游 2026-11-29  → 必须 OPERATIONAL
        openfda_pma   我们 2026-11-27 · 上游 2026-11-27  → 必须 OPERATIONAL
        openfda_maude 我们 2026-10-10 · 上游 2026-10-30  → 必须 DEGRADED（真差 20 天）
    """
    module = _registry()
    for ours, theirs in (("2026-11-29", "2026-11-29"), ("2026-11-27", "2026-11-27")):
        state, why = module.classify(_row(), produced_events=True,
                                     event_age_hours=10 * 24, expected_gap_days=1, distinct_dates=30,
                                     our_latest=ours, upstream_latest=theirs)
        assert state == "OPERATIONAL", f"{ours} vs {theirs} 是追平，不该降级：{why}"
        assert "追平上游" in why, "理由必须写清「追平」，否则读者以为是新鲜"


def test_being_behind_the_upstream_still_degrades():
    module = _registry()
    state, why = module.classify(_row(), produced_events=True,
                                 event_age_hours=60 * 24, expected_gap_days=1, distinct_dates=10,
                                 our_latest="2026-10-10", upstream_latest="2026-10-30")
    assert state == "DEGRADED", why


def test_without_an_upstream_probe_the_rule_falls_back_to_the_measured_rhythm():
    """探测失败（如 openfda_recall 的 HTTP 500）不能把源判成「健康」，也不能判成坏——
    退回按实测节拍算。"""
    module = _registry()
    state, _ = module.classify(_row(), produced_events=True,
                               event_age_hours=2 * 24, expected_gap_days=1, distinct_dates=30,
                               our_latest="2026-12-02", upstream_latest=None)
    assert state == "OPERATIONAL", "没有上游探测时应按节拍判定，而不是拒绝判定"
    state, _ = module.classify(_row(), produced_events=True,
                               event_age_hours=60 * 24, expected_gap_days=1, distinct_dates=30,
                               our_latest="2026-10-10", upstream_latest=None)
    assert state == "DEGRADED"
