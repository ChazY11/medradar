"""networks_of() 是页面判断「这条死源让哪块能力变空」的唯一映射来源。

它没有测试守着：若有人误删某网络成员、或把匹配改成子串匹配，页面会静默
显示某网络无源而不报错。这里只钉住两件事——未知源返回空列表、六个网络
各自至少有一个源——不复制 NETWORKS 的具体内容，免得测试变成第二份映射。
"""

from __future__ import annotations

from medradar.radar.source_health import NETWORKS, networks_of


def test_unknown_source_belongs_to_no_network():
    """探针里可能有只供内部计数的源，它不属于六网络——必须返回空列表，
    而不是抛异常或硬塞进某个网络。"""
    assert networks_of("some_internal_probe") == []
    assert networks_of("") == []
    assert networks_of(None) == []


def test_every_network_has_at_least_one_source():
    """六个网络名各能查到至少一个源。空网络会让页面说「这块能力没有源」，
    而实际是映射被改坏了。"""
    for name in NETWORKS:
        members = NETWORKS[name]
        assert members, f"网络 {name} 没有任何源"
        assert networks_of(members[0]) == [name] or name in networks_of(members[0])


def test_a_known_source_maps_back_to_its_network():
    """取一个确定在映射里的源，验证反向查询能找回它所在的网络。"""
    assert "C 监管" in networks_of("openfda_device")
    assert "D 科研与临床" in networks_of("pubmed")
