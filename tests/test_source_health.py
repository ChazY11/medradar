"""verdict() 的「停得最久」分支：全部停摆源都从未成功时不得静默省略。

第 432 轮：verdict() 里 old 为空（所有 stale 的 days_since 都是 None）时，
原代码只写「N 个从未成功过」，读者会以为漏了「停得最久」这一句。
修复加了 elif never 分支，明确写出「没有『停得最久』可算」。这条测试守住它。
"""

from __future__ import annotations

from medradar.radar.source_health import verdict


def test_verdict_all_never_succeeded_states_no_longest_stall():
    """全部停摆源都从未成功过时，必须明说「没有停得最久可算」，不能静默省略。"""
    payload = {
        "available": True,
        "generated_at": "2026-12-13T00:00:00Z",
        "sources": [
            {"source_id": "openalex", "status": "FAIL", "days_since": None,
             "last_success": "", "known_dead": True, "needs": ""},
            {"source_id": "openfda_maude", "status": "FAIL", "days_since": None,
             "last_success": "", "known_dead": True, "needs": ""},
        ],
    }
    text = verdict(payload)
    assert "从未成功" in text, text
    assert "停得最久" in text, text
    assert "没有" in text, text


def test_verdict_mixed_still_reports_longest_stall():
    """有 days_since 的停摆源时，仍须报出停得最久的那个。"""
    payload = {
        "available": True,
        "generated_at": "2026-12-13T00:00:00Z",
        "sources": [
            {"source_id": "openalex", "status": "FAIL", "days_since": None,
             "last_success": "", "known_dead": True, "needs": ""},
            {"source_id": "draeger_official", "status": "FAIL", "days_since": 24.0,
             "last_success": "2026-11-19", "known_dead": True, "needs": ""},
        ],
    }
    text = verdict(payload)
    assert "draeger_official" in text, text
    assert "24.0" in text, text
