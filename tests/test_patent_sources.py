"""render_markdown 的页首要如实写出「几个源、几个可用」——包括 0 个可用。

第 276 轮实测：E 网络 8 个源 0 个可用，这个结论花了半小时才确认。
页首若在 0 可用时把数字吞掉，读者会以为「没测」而不是「测了、全不可用」。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def _row(key: str, verdict: str) -> dict:
    return {"key": key, "label": key, "verdict": verdict,
            "reason": "r", "needs": "n"}


def test_zero_usable_sources_still_says_zero():
    rows = [_row("google", "blocked"), _row("epo", "needs-key")]
    page = render_markdown(rows, generated_at="2026-01-01T00:00Z")
    assert "2 个源，0 个可用" in page
    # 0 可用时不能列出任何「可用」源名
    assert "（" not in page.split("本机实测")[1].split("\n")[0]


def test_usable_sources_are_named_in_the_head():
    rows = [_row("google", "ok"), _row("epo", "needs-key")]
    page = render_markdown(rows, generated_at="2026-01-01T00:00Z")
    assert "2 个源，1 个可用" in page
    assert "google" in page.split("本机实测")[1].split("\n")[0]
