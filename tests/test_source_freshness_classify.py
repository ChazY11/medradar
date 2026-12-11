"""「上游不可用」与「这个源写坏了」要说两句话。

第 280 轮实测：`source_state.last_failure_message` 里存着真实错误——
europepmc `TransientHttpError: 503 … Search service is temporarily unavailable`，
openalex `RateLimited: 429 Too Many Requests`。旧报告只有一句
「这个源今天之前是好的」，读者会去读采集器代码，而那时该做的是等上游。
"""

from __future__ import annotations

from tools.source_freshness import classify_failure


def test_a_503_is_upstream():
    kind, _ = classify_failure("query:device_safety: TransientHttpError: 503  | body: {\"errCode\":503}")
    assert kind == "upstream"


def test_a_429_is_upstream():
    assert classify_failure("RateLimited: 429 Too Many Requests")[0] == "upstream"


def test_a_403_is_blocked_not_upstream():
    assert classify_failure("HTTP 403 Forbidden")[0] == "blocked"


def test_a_parse_error_is_ours():
    assert classify_failure("ValueError: no JSON object could be decoded")[0] == "ours"


def test_no_message_is_unknown_and_says_so():
    kind, detail = classify_failure("")
    assert kind == "unknown" and "没有记录" in detail