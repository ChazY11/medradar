"""normalize_manufacturer 的边界：FDA 抽取残片要能还原成可匹配的企业名。

缺陷 #577：器械档案把 FDA 抽取残片当作厂商名，链接不到企业。
这条护栏守住归一函数：全大写、带法律后缀、带地址尾巴的残片都要还原；
空输入必须返回空串，而不是编一个名字。
"""

from __future__ import annotations

from medradar.radar.source_health import normalize_manufacturer


def test_empty_input_returns_empty_string():
    """空输入返回空串——调用方据此判断「说不了」，而不是编一个名字。"""
    assert normalize_manufacturer("") == ""
    assert normalize_manufacturer("   ") == ""
    assert normalize_manufacturer(None) == ""


def test_legal_suffix_is_stripped():
    """带法律后缀的残片要还原成企业名。"""
    assert normalize_manufacturer("MEDTRONIC INC.") == "MEDTRONIC"
    assert normalize_manufacturer("Stryker Corporation") == "Stryker"
    assert normalize_manufacturer("Philips GmbH") == "Philips"


def test_address_tail_is_cut():
    """带地址尾巴的残片要截断到企业名。"""
    assert normalize_manufacturer("MEDTRONIC INC., 710 Medtronic Pkwy") == "MEDTRONIC"
    assert normalize_manufacturer("Abbott Laboratories, 100 Abbott Park Rd") == "Abbott Laboratories"


def test_internal_whitespace_is_collapsed():
    """内部多余空白要折叠，否则匹配会因空格数不同而失败。"""
    assert normalize_manufacturer("  Boston   Scientific  ") == "Boston Scientific"


def test_plain_name_is_unchanged():
    """没有后缀、没有地址的普通名字原样返回。"""
    assert normalize_manufacturer("Medtronic") == "Medtronic"
