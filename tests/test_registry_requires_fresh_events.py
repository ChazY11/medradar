"""第 203 轮：OPERATIONAL 必须要求**新鲜事件**，不能只要求「有事件」。

反例是实测出来的（`docs/radar/SOURCE_STALE_OPERATIONAL.md`）：

    uspto_patents 每轮产出 20 条，而那 20 条来自本地参考库的一张表，
    `bulk_patent` 最新日期 2026-09-09（91 天前）；上游 google_patents 已 297 次 503、
    patentsview DNS 不通。

旧规则 `produced = source_id in EVENT_SOURCES or real_events > 0` 只看「历史上有没有事件」，
于是它每轮都通过，被判 OPERATIONAL 并计入「18 个 OPERATIONAL」。

新规则：新鲜窗 = `max(cadence_hours * 3, 72h)`。超过就 DEGRADED，并在依据里写明
「最新一条在 N 天前——产出的可能是旧快照，不是新披露」。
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
    base = {"observations_total": 10, "consecutive_failures": 0, "cadence_hours": 24}
    base.update(kwargs)
    return base


def test_a_stale_only_source_cannot_be_operational():
    """核心断言：有事件但事件全是旧的 → DEGRADED。"""
    module = _registry()
    state, why = module.classify(_row(last_success_check_at="2026-12-09T00:00:00+00:00"),
                                 produced_events=True, event_age_hours=91 * 24)
    assert state == "DEGRADED", f"91 天前的数据不能算运转中：{state}"
    assert "旧快照" in why or "超过新鲜窗" in why


def test_a_fresh_source_is_operational_and_the_reason_states_the_window():
    module = _registry()
    state, why = module.classify(_row(last_success_check_at="2026-12-09T00:00:00+00:00"),
                                 produced_events=True, event_age_hours=2)
    assert state == "OPERATIONAL"
    assert "新鲜窗" in why, "依据必须能复核（写明窗口）"


def test_without_an_event_date_it_says_so_instead_of_pretending_to_know():
    module = _registry()
    state, why = module.classify(_row(last_success_check_at="2026-12-09T00:00:00+00:00"),
                                 produced_events=True, event_age_hours=None)
    assert state == "OPERATIONAL"
    assert "未取到" in why, "取不到日期要说明，不能默默当作新鲜"


def test_the_freshness_window_scales_with_cadence():
    """日更源 72h 窗口；周更源 cadence=168h → 窗口 504h。"""
    module = _registry()
    weekly = _row(last_success_check_at="2026-12-09T00:00:00+00:00", cadence_hours=168)
    state, _ = module.classify(weekly, produced_events=True, event_age_hours=400)
    assert state == "OPERATIONAL", "周更源 400 小时（16 天）仍应在窗口内"
    state, _ = module.classify(weekly, produced_events=True, event_age_hours=600)
    assert state == "DEGRADED"
