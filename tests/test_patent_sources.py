"""render_markdown 的页首结论：0 个可用时必须写「0 个可用」。

第 276 轮实测 8 个源 0 个可用。页首那句是读者唯一会读的结论，
若渲染把 0 写成别的（或漏写），「全被拒」会被误读成「没探测」。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def test_render_markdown_says_zero_when_no_source_usable():
    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "blocked", "reason": "HTTP 503"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
    ]
    page = render_markdown(rows, generated_at="2026-12-12")
    assert "0 个可用" in page, page[:400]


def test_render_markdown_counts_usable_sources():
    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "ok", "reason": "HTTP 200"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
    ]
    page = render_markdown(rows, generated_at="2026-12-12")
    assert "1 个可用" in page, page[:400]
