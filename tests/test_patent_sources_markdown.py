"""E 网络能力表必须可重新生成，而不是手写。

第 276 轮查「8 个源 0 个可用」花了半小时（DoH 复核、本机解析、旧网址与新网址对比）。
手写文档会腐烂；一页只要重跑一次就更新，`generated_at` 写在页首，读者一眼看得出新旧。
"""

from __future__ import annotations

from tools.patent_sources import render_markdown


def _row(key, verdict, needs="nothing", reason="", label=None):
    return {"key": key, "label": label or key, "verdict": verdict,
            "needs": needs, "reason": reason, "url": "https://example.test/"}


def test_the_page_states_how_many_sources_are_usable():
    page = render_markdown([_row("google", "blocked", reason="HTTP 503"),
                            _row("epo", "needs-key", needs="an OAuth key", reason="HTTP 403")],
                           generated_at="2026-12-11T06:00Z")
    assert "2 个源，0 个可用" in page
    assert "2026-12-11T06:00Z" in page


def test_a_usable_source_is_named():
    page = render_markdown([_row("patentsview", "ok", reason="HTTP 200 且含记录标记")],
                           generated_at="2026-12-11T06:00Z")
    assert "1 个源，1 个可用" in page and "patentsview" in page


def test_the_verdict_vocabulary_is_explained_on_the_page():
    page = render_markdown([_row("x", "gone")], generated_at="t")
    for word in ("gone", "no-address", "needs-key", "blocked", "resolver-error"):
        assert word in page, word
    # gone 必须写明「网址过期」，否则读者会去修 DNS（第 276 轮的错误就在这儿）
    assert "网址过期" in page


def test_a_pipe_in_a_reason_does_not_break_the_table():
    page = render_markdown([_row("x", "ok", reason="a|b")], generated_at="t")
    row = [line for line in page.splitlines() if line.startswith("| x |")][0]
    assert "a\\|b" in row, row