"""networks_of() 是页面判断「这条死源让哪块能力变空」的唯一映射。

它没有测试：若 NETWORKS 里某个网络名被改错、或成员被删，页面会静默显示
「不属于任何网络」，读者看不到能力缺口。这里守住两条边界：
未知源返回空列表（不是报错、不是猜一个网络），六个网络名各能查到至少一个源。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_source_belongs_to_no_network():
    """未知源必须返回空列表——空列表是「不在六网络里」的明确回答，
    不能抛异常，也不能猜一个网络。"""
    assert networks_of("__no_such_source__") == []
    assert networks_of("") == []
    assert networks_of(None) == []


def test_every_network_has_at_least_one_source():
    """六个网络名各能查到至少一个源；空网络意味着页面上一整块能力无人代表。"""
    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        assert networks_of(members[0]) == [name]


def test_a_known_source_maps_back_to_its_network():
    """已知源必须映射回它所在的网络——这是页面「死源→能力缺口」那句话的依据。"""
    assert networks_of("openalex") == ["D 科研与临床"]
    assert networks_of("uspto_patents") == ["E 知识产权"]
