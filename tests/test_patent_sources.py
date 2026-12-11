"""render_markdown 的页首计数必须来自真实判定，而不是「有行就算可用」。

第 276 轮实测：`8 个源 0 个可用` 这个结论花了半小时才敢写。页首那个数字
如果和逐行 verdict 脱节，读者会以为有源可用——所以这里守住「零可用时页首写 0」。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def test_zero_usable_sources_says_zero_in_the_header():
    """所有源都不是 ok 时，页首必须写「0 个可用」，不能因为「有行」就报成可用。"""
    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "blocked", "reason": "HTTP 503"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
        {"key": "patentsview", "label": "PatentsView", "verdict": "gone", "reason": "NXDOMAIN"},
    ]
    page = render_markdown(rows, generated_at="2026-01-01T00:00:00Z")
    assert "0 个可用" in page
    assert "3 个可用" not in page


def test_usable_count_matches_ok_rows():
    """页首的可用数必须等于 verdict==ok 的行数，不多不少。"""
    rows = [
        {"key": "a", "label": "A", "verdict": "ok", "reason": "HTTP 200"},
        {"key": "b", "label": "B", "verdict": "blocked", "reason": "HTTP 503"},
    ]
    page = render_markdown(rows, generated_at="2026-01-01T00:00:00Z")
    assert "1 个可用" in page
    assert "2 个可用" not in page
