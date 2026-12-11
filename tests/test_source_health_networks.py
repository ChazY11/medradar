"""networks_of() 是「死源让哪块能力变空」的唯一映射，必须守住两条边界。

它被 /sources 页面直接调用（source_health.py 注释：这份映射是唯一来源，
运维工具反过来引用它）。映射被改坏时页面不会报错，只会静默少一块能力——
所以这里钉住：未知源返回空列表、六个网络名各至少有一个源。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_source_belongs_to_no_network():
    assert networks_of("not_a_real_source") == []
    assert networks_of("") == []
    assert networks_of(None) == []


def test_every_network_has_at_least_one_source():
    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        for source in members:
            assert name in networks_of(source), f"{source} 应属于 {name}"


def test_a_known_source_maps_back_to_its_network():
    assert networks_of("openalex") == ["D 科研与临床"]
    assert networks_of("uspto_patents") == ["E 知识产权"]
