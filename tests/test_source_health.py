"""classify_failure 的 unknown 分支：没有记录原因时不能归到我方。

第 45 轮补了 blocked（403）、第 46 轮补了 ours（无标记），但空原因这条分支一直没有测试。
若有人把空串并进 ours，页面会把「没记录原因」说成「我们这边的问题」，
读者会去读采集器，而真正该做的是先把失败原因记下来。
"""

from __future__ import annotations

from medradar.radar.source_health import FAILURE_KIND_LABEL, classify_failure


def test_empty_message_is_unknown_not_ours():
    kind, detail = classify_failure("")
    assert kind == "unknown"
    assert detail == "没有记录失败原因"


def test_whitespace_only_message_is_unknown():
    """只有空白也算没记录原因——strip 之后为空，不能落进 ours。"""
    kind, _ = classify_failure("   \n\t ")
    assert kind == "unknown"


def test_unknown_has_a_label_for_the_page():
    """页面按 kind 取标签；unknown 必须有对应的一句话，否则 KeyError。"""
    assert "unknown" in FAILURE_KIND_LABEL
    assert FAILURE_KIND_LABEL["unknown"] == "没有记录失败原因"
