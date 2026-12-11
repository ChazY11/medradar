"""networks_of() 是「这条死源让哪块能力变空」的唯一映射，页面与运维工具都读它。

两条边界必须锁住：未知源返回空列表（不是猜一个网络），六个网络名各能查到至少一个源
（否则页面会把整块能力静默显示成「不属于任何网络」）。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_source_returns_empty_list():
    assert networks_of("no_such_source") == []
    assert networks_of("") == []
    assert networks_of(None) == []


def test_every_network_has_at_least_one_source():
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        assert networks_of(members[0]) == [name] or name in networks_of(members[0])


def test_known_source_maps_to_its_network():
    assert networks_of("openalex") == ["D 科研与临床"]
    assert networks_of("uspto_patents") == ["E 知识产权"]
