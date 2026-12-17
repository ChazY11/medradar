"""PROMETHEUS Round 39: blocked sources show historical failures, not active consecutive retries."""
from __future__ import annotations

from medradar.radar.source_health import failure_counter_label


def test_blocked_source_counter_is_labelled_historical():
    assert failure_counter_label({"access_state": "BLOCKED", "consecutive_failures": 1986}) == (
        "历史失败 1986 次（访问策略已停用，不再调度）")
    assert failure_counter_label({"access_state": "ENABLED", "consecutive_failures": 916}) == "连续失败 916 次"
    assert failure_counter_label({}) == "—"
