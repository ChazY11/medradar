"""PROMETHEUS Round 44: source gap wording distinguishes Retry-After deferral and BLOCKED sources."""
from __future__ import annotations

from medradar.radar.coverage import source_gap


def test_deferred_source_gap_says_retry_after():
    gap = source_gap({"source_id": "openalex", "status": "FAILED", "consecutive_failures": 916,
                      "access_state": "ENABLED", "reason": "RateLimited: 429",
                      "last_success": "2026-12-06T03:47:18+00:00",
                      "deferred_until": "2026-12-18T05:40:00+00:00"})
    assert gap is not None
    assert "暂缓重试" in gap["title"] and "Retry-After" in gap["detail"]
    assert "2026-12-18T05:40:00" in gap["detail"] and "连续失败 916 次" in gap["detail"]


def test_blocked_source_gap_says_historical_and_disabled():
    gap = source_gap({"source_id": "draeger_official", "status": "FAILED", "consecutive_failures": 1986,
                      "access_state": "BLOCKED", "last_success": "2026-11-19T13:07:51+00:00"})
    assert gap is not None
    assert "已按访问策略停用" in gap["title"] and "历史失败 1986 次" in gap["detail"]


def test_normal_source_gap_and_healthy():
    gap = source_gap({"source_id": "x", "status": "FAILED", "consecutive_failures": 7, "access_state": "ENABLED"})
    assert gap is not None and "持续失败" in gap["title"]
    assert source_gap({"source_id": "x", "status": "OK", "consecutive_failures": 0}) is None
