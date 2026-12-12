"""render_markdown 的页首计数：没有可用源时必须写「0 个可用」。

第 112 轮：render_markdown 是 patent_sources 唯一对外交付物。若它在全部源
不可用时仍写「N 个可用」或干脆不写计数，读者会把「一个都连不上」读成「有源可用」，
正是第 276 轮花半小时才查清的那种错。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def _row(key: str, verdict: str, reason: str = "") -> dict:
    return {"key": key, "label": key, "url": f"https://example.invalid/{key}",
            "verdict": verdict, "reason": reason}


def test_no_usable_source_writes_zero_available():
    """全部源都不可用时，页首必须写「0 个可用」。"""
    rows = [_row("google", "blocked", "HTTP 503"),
            _row("epo", "needs-key", "HTTP 403"),
            _row("patentsview", "gone", "NXDOMAIN")]
    page = render_markdown(rows, generated_at="2026-12-12")
    assert "0 个可用" in page


def test_one_usable_source_writes_one_available():
    """只有一个 ok 时写「1 个可用」，不能把 blocked 也算进去。"""
    rows = [_row("google", "ok", "HTTP 200 且含记录标记"),
            _row("epo", "needs-key", "HTTP 403")]
    page = render_markdown(rows, generated_at="2026-12-12")
    assert "1 个可用" in page
    assert "2 个可用" not in page
