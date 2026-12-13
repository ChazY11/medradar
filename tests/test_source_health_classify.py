"""classify_failure 的状态码边界：纯数字错误码不得被当成 HTTP 5xx。

第 457 轮：_UPSTREAM_MARKERS 里的 '500'/'503' 用 (?<!\\d)…(?!\\d) 判独立成词，
但既有测试没有覆盖「错误码里嵌着 500」这一形状。若正则退化成子串匹配，
'error 15003' 会被判成 upstream，页面就会对读者说「等它，不是我们的采集器」，
而实际要改的是我们自己的代码——这正是 classify_failure 存在的理由。
"""

from __future__ import annotations

from medradar.radar.source_health import classify_failure


def test_embedded_status_code_is_not_upstream():
    """'15003' 里的 500 不是 HTTP 500，必须归到 ours。"""
    kind, _ = classify_failure("error 15003")
    assert kind == "ours", kind


def test_bare_status_code_is_upstream():
    """独立成词的 503 才是上游不可用。"""
    kind, _ = classify_failure("HTTP 503 Service Unavailable")
    assert kind == "upstream", kind


def test_empty_message_is_unknown():
    """没有记录失败原因时不得猜成 upstream。"""
    kind, _ = classify_failure("")
    assert kind == "unknown", kind
