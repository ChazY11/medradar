"""networks_of() 是页面判断「这条死源让哪块能力变空」的唯一映射（NETWORKS）。

若某个网络的成员被误删或改名，该网络会静默变成永远查不到源，页面就会把
「这块能力没有源」和「这块能力的源都死了」混为一谈。这条测试守住映射本身。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_and_empty_source_return_empty_list():
    """空串、纯空白、未知源都必须返回空列表——若匹配放宽成子串或漏了 strip，
    空串会误命中某个网络，覆盖判断就错了。"""
    assert networks_of("") == []
    assert networks_of("   ") == []
    assert networks_of("no_such_source") == []


def test_every_network_has_at_least_one_source():
    """六个网络名各自必须能查到至少一个源，且成员反查回同一网络。"""
    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        for source in members:
            assert name in networks_of(source), f"{source} 查不到所属网络 {name}"
