"""classify_failure 决定页面说「等它」还是「查我们」——顺序错了读者就白等。"""

from __future__ import annotations

from medradar.radar.source_health import FAILURE_KIND_LABEL, classify_failure


def test_403_is_blocked_not_upstream():
    # 403 里没有 5xx 标记，但若判断顺序被改成先看 5xx，这里会翻成 upstream。
    kind, _ = classify_failure("HTTP 403 Forbidden")
    assert kind == "blocked"


def test_5xx_is_upstream():
    for message in ("503 Service Unavailable", "502 bad gateway", "504 timeout"):
        kind, _ = classify_failure(message)
        assert kind == "upstream", message


def test_empty_message_is_unknown_not_ours():
    # 没记录原因 ≠ 我们的 bug；页面必须说「没有记录失败原因」。
    kind, detail = classify_failure("")
    assert kind == "unknown"
    assert detail == "没有记录失败原因"


def test_unrecognised_message_is_ours():
    kind, _ = classify_failure("KeyError: 'device_name'")
    assert kind == "ours"


def test_every_kind_has_a_page_label():
    for kind in ("upstream", "blocked", "ours", "unknown"):
        assert kind in FAILURE_KIND_LABEL
