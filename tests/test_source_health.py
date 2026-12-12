"""normalize_manufacturer 必须剥掉 FDA 抽取残片里的地址尾巴。

缺陷 #577：器械档案直接展示 FDA 抽取残片（全大写、带地址尾巴、带 Inc. 后缀），
厂商名无法与已知企业匹配、链接不到企业页。docstring 声称「去掉地址尾巴」，
这条测试守住它——否则归一化只去后缀，链接依旧失败。
"""

from __future__ import annotations

from medradar.radar.source_health import normalize_manufacturer


def test_normalize_manufacturer_strips_address_tail():
    """带地址尾巴的 FDA 残片必须归一到企业名，地址不进结果。"""
    raw = "MEDTRONIC INC, 710 MEDTRONIC PKWY, MINNEAPOLIS MN 55432"
    got = normalize_manufacturer(raw)
    assert "PKWY" not in got.upper(), got
    assert "55432" not in got, got
    assert got.upper().startswith("MEDTRONIC"), got


def test_normalize_manufacturer_empty_is_empty():
    """空输入返回空串——调用方据此说「说不了」，不编名字。"""
    assert normalize_manufacturer("") == ""
    assert normalize_manufacturer("   ") == ""
