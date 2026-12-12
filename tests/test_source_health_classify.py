"""classify_failure 的分支护栏：上游 5xx 归 upstream，403 归 blocked，空串归 unknown。

第 109 轮：`classify_failure()` 是 /sources 页面「该等还是该查」的唯一判据，
但此前没有任何测试。`_UPSTREAM_MARKERS` 里含 500/502/503/504，而 403 分支写在它
前面——顺序若被调换，403 会被当成上游故障，页面就会让读者「等它」而不是「换通道」。
"""

from __future__ import annotations

import pytest

from medradar.radar.source_health import FAILURE_KIND_LABEL, classify_failure


@pytest.mark.parametrize("message", [
    "HTTP 503 Service Unavailable",
    "502 Bad Gateway",
    "504 Gateway Timeout",
    "500 Internal Server Error",
    "429 Too Many Requests",
    "request timed out after 30s",
])
def test_upstream_5xx_is_upstream(message: str):
    """上游 5xx / 429 / 超时都归 upstream——读者该等，不是该查我们的采集器。"""
    kind, detail = classify_failure(message)
    assert kind == "upstream"
    assert detail == message[:160]


@pytest.mark.parametrize("message", [
    "HTTP 403 Forbidden",
    "access_blocked by vendor",
])
def test_403_is_blocked_not_upstream(message: str):
    """403 必须先于 5xx 判定：否则页面会把「对方拒绝我们」说成「上游不可用」。"""
    kind, _ = classify_failure(message)
    assert kind == "blocked"


def test_empty_message_is_unknown_not_ours():
    """没记录原因时是 unknown，不能默认成「我们这边的问题」。"""
    kind, detail = classify_failure("")
    assert kind == "unknown"
    assert detail == "没有记录失败原因"


def test_unrecognised_message_is_ours():
    """认不出的失败归 ours——要读采集器，而不是假装是上游。"""
    kind, detail = classify_failure("KeyError: 'device_name'")
    assert kind == "ours"
    assert detail == "KeyError: 'device_name'"


def test_every_kind_has_a_label():
    """页面直接打印 FAILURE_KIND_LABEL[kind]，四个分支缺一个就会 KeyError。"""
    for kind in ("upstream", "blocked", "ours", "unknown"):
        assert kind in FAILURE_KIND_LABEL
