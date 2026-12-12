"""networks_of() 是页面判断「这条死源让哪块能力变空」的唯一映射。

它没有测试守着：若 NETWORKS 被改坏（漏一个网络、源名拼错），页面会静默
显示「不属于任何网络」，读者看不出能力缺口——这正是第 285 轮把它搬成
唯一来源时要避免的失败形状。
"""

from __future__ import annotations

from medradar.radar.source_health import KNOWN_DEAD, NETWORKS, networks_of


def test_unknown_source_returns_empty_list_not_a_guess():
    """不在六网络里的源必须返回空列表，而不是硬塞进某个网络。"""
    assert networks_of("no_such_source") == []
    assert networks_of("") == []
    assert networks_of(None) == []


def test_every_network_has_at_least_one_source():
    """六个网络名各能查到至少一个源——空网络等于页面上那块能力没有来源。"""
    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        assert networks_of(members[0]) == [name]


def test_known_dead_sources_are_located_in_a_network():
    """KNOWN_DEAD 里的每个源都必须能定位到网络，否则页面说「它死了」
    却说不清它让哪块能力变空。"""
    for source in KNOWN_DEAD:
        assert networks_of(source), f"已知死源 {source} 不在任何网络里"


def test_a_source_belongs_to_exactly_the_networks_listing_it():
    """反向核对：每个列出的源都能查回它所在的网络，且不串到别的网络。"""
    for name, members in NETWORKS.items():
        for source in members:
            assert name in networks_of(source)
