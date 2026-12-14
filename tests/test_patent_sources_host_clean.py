"""#790：专利探测前的 _host_is_clean 必须拒绝主机名伪装。

第 669 轮：全角字符（／．＠）在部分浏览器会被规范化为 ASCII 分隔符，
`https://api.patentsview.org／evil.com` 的 hostname 仍是白名单主机，
但读者点开落到别处。探测若放行，会把伪装链接的 200 当成「源可用」。
"""

from __future__ import annotations

from tools.patent_sources import _host_is_clean


def test_clean_url_is_accepted():
    assert _host_is_clean("https://api.patentsview.org/patents/query?q=x")


def test_fullwidth_slash_is_rejected():
    """全角斜杠伪装：hostname 仍是白名单主机，但读者点开落到别处。"""
    assert not _host_is_clean("https://api.patentsview.org／evil.com/patents/query")


def test_fullwidth_at_is_rejected():
    assert not _host_is_clean("https://api.patentsview.org＠evil.com/patents/query")


def test_fullwidth_dot_is_rejected():
    assert not _host_is_clean("https://api.patentsview.org．evil.com/patents/query")


def test_backslash_still_rejected():
    """第 644 轮已修的反斜杠伪装不能被本轮改动放过。"""
    assert not _host_is_clean("https://api.patentsview.org\\@evil.com/patents/query")
