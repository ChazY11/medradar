"""render_markdown 的「0 个可用」页首：没有可用源时必须明说。

第 276 轮实测 8 个源 0 个可用。若渲染退化成静默空表，读者会以为探测没跑，
而不是「跑了、全不可用」——两种结论动作完全不同。这条守住页首文案。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def test_render_markdown_says_zero_usable_when_none_ok():
    """全部源都不可用时，页首必须写「0 个可用」。"""
    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "blocked", "reason": "HTTP 503"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
    ]
    page = render_markdown(rows)
    assert "0 个可用" in page, page[:400]


def test_render_markdown_counts_usable_sources():
    """有可用源时页首写实际可用数，不能恒为 0。"""
    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "ok", "reason": "HTTP 200"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
    ]
    page = render_markdown(rows)
    assert "1 个可用" in page, page[:400]


def test_render_markdown_counts_two_usable_sources():
    """两个源可用时写「2 个可用」——锁住计数口径是 verdict=='ok'，不是别的字段。"""
    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "ok", "reason": "HTTP 200"},
        {"key": "espacenet", "label": "Espacenet", "verdict": "ok", "reason": "HTTP 200"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
    ]
    page = render_markdown(rows)
    assert "2 个可用" in page, page[:400]
    assert "0 个可用" not in page, page[:400]
