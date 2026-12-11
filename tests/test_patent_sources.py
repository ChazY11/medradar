"""render_markdown 的页首必须把「几个源、几个可用」写清楚。

第 276 轮实测的真实场景是「8 个源 0 个可用」——此时页首不能只写「8 个源」
而漏掉「0 个可用」，否则读者会以为有源能用。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def _row(key: str, verdict: str) -> dict:
    return {"key": key, "label": key, "verdict": verdict, "reason": "r", "needs": "n"}


def test_zero_usable_sources_says_zero_in_the_header():
    rows = [_row("google", "blocked"), _row("epo", "needs-key")]
    page = render_markdown(rows, generated_at="2026-01-01T00:00Z")
    assert "2 个源，0 个可用" in page
    # 没有可用源时不应出现括号里的源名列表
    assert "（" not in page.split("\n")[4]


def test_usable_sources_are_named_in_the_header():
    rows = [_row("google", "blocked"), _row("lens", "ok")]
    page = render_markdown(rows, generated_at="2026-01-01T00:00Z")
    assert "2 个源，1 个可用" in page
    assert "lens" in page.split("\n")[4]
