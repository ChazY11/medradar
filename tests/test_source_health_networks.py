"""networks_of 的边界：未知源返回空列表，六个网络名各能查到至少一个源。

第 104 轮：NETWORKS 是页面判断「这条死源让哪块能力变空」的唯一映射。
若它被改名或删项，networks_of 对已知源也返回空列表，页面会静默说
「不属于任何网络」——这是假结论。这条分界必须由测试守住。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_source_returns_empty_list():
    """不在六网络里的源返回空列表，而不是崩掉或猜一个网络。"""
    assert networks_of("no_such_source") == []
    assert networks_of("") == []


def test_every_network_has_at_least_one_source():
    """六个网络名各能查到至少一个源——否则页面会漏掉一整块能力。"""
    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        assert networks_of(members[0]) == [name]


def test_known_source_maps_to_its_network():
    """已知源要能反查到它所属的网络名。"""
    assert networks_of("openalex") == ["D 科研与临床"]
    assert networks_of("uspto_patents") == ["E 知识产权"]
