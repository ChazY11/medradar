"""networks_of 的边界：未知源必须返回空列表，六个网络名各能查到至少一个源。

第 285 轮把 NETWORKS 从 tools/ops/source_registry.py 搬进产品侧，成为
「这条死源让哪块能力变空」的唯一来源。若未知源被误匹配，或某个网络名
拼错/被清空，页面会把死源归到错误网络，或说「没有能力受影响」。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_source_returns_empty_list():
    """不在六网络里的源（例如只供内部计数的探针）必须返回空列表，不能瞎归。"""
    assert networks_of("no_such_source_xyz") == []
    assert networks_of("") == []
    assert networks_of(None) == []


def test_every_network_has_at_least_one_source():
    """六个网络名各能查到至少一个源——空网络等于「这块能力没有源」。"""
    assert len(NETWORKS) == 6, sorted(NETWORKS)
    for name, members in NETWORKS.items():
        assert members, f"网络 {name} 没有任何源"
        for source in members:
            assert name in networks_of(source), (name, source)


def test_known_source_maps_to_its_network():
    """抽查两个已知源，确认归属正确（防止映射被整体挪错）。"""
    assert networks_of("sec_edgar") == ["A 商业与战略"]
    assert networks_of("openalex") == ["D 科研与临床"]
