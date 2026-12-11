"""classify_failure 的四个分支各说一句话，读者据此决定「等」还是「查」。

第 284 轮把这段判断从 tools/source_freshness.py 搬进产品侧，就是为了让页面和检查器
用同一条判断。搬过来之后没有测试守住 blocked 分支——若有人把 403 并进上游标记，
「对方拒绝我们」会被说成「上游不可用（等它）」，读者就会一直等一个不会恢复的源。
"""

from __future__ import annotations

from medradar.radar.source_health import FAILURE_KIND_LABEL, classify_failure


def test_403_is_blocked_not_upstream():
    """403 是对方拒绝我们，不是上游临时不可用——两者的处置相反（换通道 vs 等它）。"""
    kind, detail = classify_failure("HTTP 403 Forbidden")
    assert kind == "blocked"
    assert "403" in detail


def test_access_blocked_marker_is_blocked():
    kind, _ = classify_failure("access_blocked by vendor")
    assert kind == "blocked"


def test_5xx_is_upstream():
    kind, _ = classify_failure("503 Service Unavailable")
    assert kind == "upstream"


def test_empty_message_is_unknown_not_ours():
    """没有记录原因时不能说成「我们这边的问题」——那是猜。"""
    kind, detail = classify_failure("")
    assert kind == "unknown"
    assert detail


def test_unrecognised_message_is_ours():
    kind, _ = classify_failure("KeyError: 'device_name'")
    assert kind == "ours"


def test_every_kind_has_a_label():
    """页面直接打印 FAILURE_KIND_LABEL[kind]，缺一个键就是 KeyError。"""
    for kind in ("upstream", "blocked", "ours", "unknown"):
        assert kind in FAILURE_KIND_LABEL
