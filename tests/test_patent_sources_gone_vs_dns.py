"""「网址已不存在」不等于「本机 DNS 坏了」。

第 276 轮实测：`search.patentsview.org` 在 Cloudflare DoH 上是 **status=3（NXDOMAIN）**，
本机也解析不出——那个网址已经不存在。旧文案把它写成「域名在本机解析不了（NXDOMAIN 或 NODATA）」，
读者会去修 DNS，而真实动作是**换网址**。`bulkdata.uspto.gov` 同理：NOERROR 但没有 A 记录。
"""

from __future__ import annotations

import socket

from tools import patent_sources as ps


def _resolver_raising(code):
    def resolve(host, port):
        raise socket.gaierror(code, "fake")
    return resolve


def test_nxdomain_is_reported_as_gone_not_as_our_dns():
    state, why = ps._classify_resolution("search.patentsview.org",
                                        resolver=_resolver_raising(socket.EAI_NONAME))
    assert state == "gone" and "网址过期" in why, (state, why)


def test_a_temporary_resolver_failure_is_not_a_dead_url():
    state, why = ps._classify_resolution("example.org",
                                        resolver=_resolver_raising(socket.EAI_AGAIN))
    assert state == "resolver-error" and "稍后重试" in why, (state, why)


def test_a_name_with_no_addresses_is_distinguished():
    state, why = ps._classify_resolution("bulkdata.uspto.gov", resolver=lambda host, port: [])
    assert state == "no-address" and "没有地址" in why, (state, why)


def test_a_live_name_resolves():
    state, _ = ps._classify_resolution("api.patentsview.org",
                                       resolver=lambda host, port: [(2, 1, 6, "", ("1.2.3.4", 443))])
    assert state == "ok"