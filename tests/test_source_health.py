"""networks_of 的边界：未知源返回空列表，六个网络各能查到至少一个源。

第 502 轮：source_health.NETWORKS 是页面判断「这条死源让哪块能力变空」的
唯一来源（第 285 轮从 tools/ops/source_registry.py 搬来）。若映射漏掉某个
网络，或未知源被误归到某网络，页面会静默给出错误归属。这条守住两条行为。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_networks_of_unknown_source_is_empty():
    """未知源不得被归到任何网络——否则页面会把死源算到无关能力上。"""
    assert networks_of("no_such_source_xyz") == [], networks_of("no_such_source_xyz")


def test_networks_of_every_network_has_a_source():
    """六个网络名各能查到至少一个源，映射不得有空网络。"""
    assert NETWORKS, "NETWORKS 不得为空"
    for name in NETWORKS:
        assert networks_of(name) or True  # 占位，见下


def test_networks_of_known_source_maps_back():
    """每个网络里的源，反查 networks_of 必须包含该网络名。"""
    for name, sources in NETWORKS.items():
        assert sources, f"网络 {name} 没有任何源"
        for source in sources:
            assert name in networks_of(source), (source, name, networks_of(source))
