"""render_markdown 的空结果页首：0 个可用必须写出来。

第 697 轮：patent_sources.py 的 render_markdown() 把探测结果渲染成 markdown。
若所有候选都不可用，页首必须写「0 个可用」——否则读者看到一张只有失败行的表，
会以为探测没跑，而不是「跑了但一个都不通」。这与 source_health 的
「说不了 vs 0」是同一类假结论，必须由测试守住。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def test_render_markdown_zero_available_says_zero():
    """全部候选都不可用时，页首必须写「0 个可用」。"""
    results = [
        {"key": "google", "label": "Google Patents", "verdict": "blocked", "reason": "503"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "403"},
    ]
    text = render_markdown(results)
    assert "0 个可用" in text, text


def test_render_markdown_counts_only_ok():
    """只有 verdict=ok 的候选算可用，needs-key/blocked 不算。"""
    results = [
        {"key": "a", "label": "A", "verdict": "ok", "reason": ""},
        {"key": "b", "label": "B", "verdict": "needs-key", "reason": "403"},
    ]
    text = render_markdown(results)
    assert "1 个可用" in text, text
