"""patent_sources 的解析分类：NXDOMAIN 与 NODATA 是两件事。

第 276 轮把「网址已不存在」与「名字在、没地址」分开写，因为前者要换网址、
后者要换解析路径。这条分界没有测试守着，下一个人很容易把两者合并回
「本机解析不了」。
"""

from __future__ import annotations

import socket

from tools.patent_sources import _classify_resolution


def test_nxdomain_is_gone_not_a_local_dns_problem():
    """EAI_NONAME = 网址已不存在，结论必须是 gone（要换网址），不是 resolver-error。"""

    def resolver(host, port):
        raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")

    state, why = _classify_resolution("search.patentsview.org", resolver=resolver)
    assert state == "gone"
    assert "NXDOMAIN" in why


def test_empty_answer_is_no_address_not_gone():
    """名字存在但没有 A 记录（NODATA）时是 no-address——换网址没用，要换解析路径。"""

    def resolver(host, port):
        return []

    state, why = _classify_resolution("bulkdata.uspto.gov", resolver=resolver)
    assert state == "no-address"
    assert "NODATA" in why


def test_temporary_failure_is_resolver_error_not_gone():
    """EAI_AGAIN 是临时失败，不能报成 gone——否则会误换一个正常的网址。"""

    def resolver(host, port):
        raise socket.gaierror(socket.EAI_AGAIN, "Temporary failure in name resolution")

    state, _ = _classify_resolution("api.patentsview.org", resolver=resolver)
    assert state == "resolver-error"


def test_a_resolved_name_is_ok():
    def resolver(host, port):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443))]

    state, why = _classify_resolution("data.uspto.gov", resolver=resolver)
    assert state == "ok"
    assert why == ""


def test_render_markdown_says_zero_available_when_no_source_works():
    """全部源都不可用时，页首必须写「0 个可用」——不能留空，也不能写成「8 个可用」。"""
    from tools.patent_sources import render_markdown

    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "blocked", "reason": "HTTP 503"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
        {"key": "patentsview", "label": "PatentsView", "verdict": "gone", "reason": "NXDOMAIN"},
    ]
    page = render_markdown(rows, generated_at="2026-12-05T00:00:00Z")
    assert "0 个可用" in page
    assert "3 个可用" not in page
    assert "3 个源" in page or "3 个候选" in page


def test_render_markdown_counts_exactly_one_ok_source():
    """只有一个源 verdict 为 ok 时，页首必须写「1 个可用」——不能把候选数当可用数。"""
    from tools.patent_sources import render_markdown

    rows = [
        {"key": "google", "label": "Google Patents", "verdict": "ok", "reason": "HTTP 200"},
        {"key": "epo", "label": "EPO OPS", "verdict": "needs-key", "reason": "HTTP 403"},
        {"key": "patentsview", "label": "PatentsView", "verdict": "gone", "reason": "NXDOMAIN"},
    ]
    page = render_markdown(rows, generated_at="2026-12-05T00:00:00Z")
    assert "1 个可用" in page
    assert "3 个可用" not in page
    assert "0 个可用" not in page


def test_render_markdown_with_empty_rows_still_says_zero_available():
    """探测一行都没产出（rows 为空）时，页首仍要写「0 个可用」，不能崩也不能留空。

    这是「全部源都不可用」的极端形状：连 verdict 行都没有。若 render_markdown
    对空列表除零或直接跳过页首，读者会看到一页没有结论的表格。
    """
    from tools.patent_sources import render_markdown

    page = render_markdown([], generated_at="2026-12-05T00:00:00Z")
    assert "0 个可用" in page
    assert "0 个源" in page or "0 个候选" in page
