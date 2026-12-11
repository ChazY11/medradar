"""networks_of 的两个边界：未知源返回空、六个网络各有源。

页面用这份映射说「这条死源让哪块能力变空」。若未知源被误判属于某网络，
页面会把一条无关的失败算到某个情报网络头上；若某个网络名在映射里没有源，
页面会静默显示该网络「无源」而不是「映射漏了」。两条都要守住。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_source_returns_empty_list():
    assert networks_of("no_such_source") == []
    assert networks_of("") == []
    assert networks_of(None) == []


def test_every_network_has_at_least_one_source():
    assert len(NETWORKS) == 6
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"


def test_a_known_source_maps_back_to_its_network():
    assert "C 监管" in networks_of("openfda_maude")
    assert "D 科研与临床" in networks_of("openalex")
    assert "B 媒体与长尾" in networks_of("draeger_official")
