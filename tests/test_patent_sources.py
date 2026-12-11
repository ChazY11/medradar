"""render_markdown 是纯函数：给定探测结果，页首必须如实报「几个源、几个可用」。

第 276 轮实测 `8 个源 0 个可用` 这个结论花了半小时才确认；页首若把 0 写成别的数，
读者会以为专利线还有可用源。这条测试只守页首那一行，不碰判定逻辑。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def _row(key: str, verdict: str) -> dict:
    return {"key": key, "label": key, "verdict": verdict, "reason": "r", "needs": "n"}


def test_zero_usable_sources_says_zero_in_the_header():
    rows = [_row("google", "blocked"), _row("epo", "needs-key")]
    page = render_markdown(rows, generated_at="2026-01-01T00:00Z")
    assert "2 个源，0 个可用" in page
    # 没有可用源时不能凭空列出源名。
    assert "（" not in page.split("本机实测")[1].split("\n")[0]


def test_usable_sources_are_named_in_the_header():
    rows = [_row("google", "blocked"), _row("patentsview", "ok")]
    page = render_markdown(rows, generated_at="2026-01-01T00:00Z")
    assert "2 个源，1 个可用" in page
    assert "patentsview" in page.split("本机实测")[1].split("\n")[0]
