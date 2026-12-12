"""classify_failure 的边界：空原因归 unknown，不归 ours。

第 111 轮：classify_failure() 是 /sources 页面「该等还是该查」的唯一闸门。
空消息若被归成 ours，读者会被指去查采集器，而实际只是没记录原因。
第 109 轮补了 5xx/403 的归类，这条空分支一直没人守。
"""

from __future__ import annotations

from medradar.radar.source_health import classify_failure


def test_empty_message_is_unknown_not_ours():
    """没有记录失败原因时返回 unknown——不能冒充「我们这边的问题」。"""
    kind, detail = classify_failure("")
    assert kind == "unknown"
    assert detail == "没有记录失败原因"


def test_whitespace_only_message_is_unknown():
    """只有空白也算没记录原因。"""
    assert classify_failure("   \n\t ")[0] == "unknown"


def test_unrecognised_message_is_ours():
    """有内容但不含上游/拒绝标记——归 ours，要读采集器。"""
    kind, detail = classify_failure("KeyError: 'device_name'")
    assert kind == "ours"
    assert detail == "KeyError: 'device_name'"
