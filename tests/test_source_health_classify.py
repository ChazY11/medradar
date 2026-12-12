"""classify_failure 的分界：403 是「对方拒绝」，503 是「上游不可用」。

第 264 轮：这是 /sources 页面告诉读者「该等还是该查」的唯一判据，
但此前没有任何测试。两者处置相反——403 等下去永远不会恢复。
"""

from __future__ import annotations

from medradar.radar.source_health import classify_failure


def test_403_is_blocked_not_upstream():
    """403 是对方拒绝我们，必须归 blocked；归成 upstream 会让读者一直等。"""
    kind, _ = classify_failure("HTTP 403 Forbidden")
    assert kind == "blocked", kind


def test_503_is_upstream():
    """503 是上游不可用，归 upstream（等它）。"""
    kind, _ = classify_failure("HTTP 503 Service Unavailable")
    assert kind == "upstream", kind


def test_empty_message_is_unknown():
    """没有记录失败原因时不能说成「我们这边的问题」。"""
    kind, _ = classify_failure("")
    assert kind == "unknown", kind


def test_unrecognized_message_is_ours():
    """认不出的失败归 ours（要读采集器），不能默认成上游。"""
    kind, _ = classify_failure("KeyError: 'product_id'")
    assert kind == "ours", kind
