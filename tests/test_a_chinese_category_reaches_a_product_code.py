"""A Chinese engineer must be able to search a product category, in Chinese.

Measured 2026-12-13 (round 327) against production, 13 intent pairs, same question asked in both
languages:

    中文无结果 9/13 · 英文无结果 7/13
    超声刀 / 吻合器 / 血管闭合 → 没有找到        ultrasonic / stapler / vessel sealing → 没有找到
    美敦力 / 强生 / 柯惠 → 命中                  Medtronic / Johnson / Covidien → 命中
    爱惜康 → 没有找到                            Ethicon → 命中

Only company names resolved. Two causes, both in code: `CATEGORY_ALIASES` had 26 rows and not one for
surgical energy or stapling, and there was no category → FDA-product-code bridge — but the product code
(LFL / GEI / GAG / GDW) is the only key this site can answer a category with.

These tests pin the bridge, not the wording of the page.
"""

from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar.aliases import (CATEGORY_PRODUCT_CODES, lookup_product_codes)  # noqa: E402


def test_a_chinese_category_reaches_a_product_code():
    hits = lookup_product_codes("超声刀")
    assert hits and hits[0]["codes"] == ["LFL"]


def test_the_stapler_family_reaches_both_its_codes():
    """吻合器是器械（GAG）+ 可植入钉（GDW）；只给一个码会漏掉另一半。"""
    hits = lookup_product_codes("吻合器")
    assert hits and hits[0]["codes"] == ["GAG", "GDW"]


def test_vessel_sealing_reaches_the_electrosurgical_code():
    assert lookup_product_codes("血管闭合")[0]["codes"] == ["GEI"]


def test_the_longest_chinese_term_wins():
    """「切割吻合器」不能被当成泛泛的「吻合器」——它自己的标签要出现。"""
    hits = lookup_product_codes("切割吻合器")
    assert hits[0]["label"] == "切割吻合器"


def test_english_category_words_use_the_same_bridge():
    """第一版只匹配整串 canonical，于是 ultrasonic 仍然搜不到——等于没修。"""
    assert lookup_product_codes("ultrasonic")[0]["codes"] == ["LFL"]
    assert lookup_product_codes("stapler")[0]["codes"] == ["GAG", "GDW"]
    assert lookup_product_codes("vessel sealing")[0]["codes"] == ["GEI"]


def test_a_reload_goes_to_the_implantable_staple_code():
    assert lookup_product_codes("钉仓")[0]["codes"] == ["GDW"]


def test_a_company_name_is_not_a_category():
    """厂商名必须留给公司页：把它当品类会跳到产品码页，答非所问。"""
    assert lookup_product_codes("美敦力") == []


def test_category_plus_company_still_resolves_the_category():
    hits = lookup_product_codes("美敦力 超声刀")
    assert hits and hits[0]["codes"] == ["LFL"]


def test_the_bridge_covers_the_surgical_energy_field():
    """创始人指出的那一整个领域：词表里一条都没有，现在必须有。"""
    codes = {code for _c, _l, codes, _t in CATEGORY_PRODUCT_CODES for code in codes}
    assert {"LFL", "GEI", "GAG", "GDW"} <= codes


def test_the_search_route_uses_the_bridge_before_the_generic_category_answer():
    """顺序是质量的一部分，不只是风格。

    仓库里本来就有一条品类通道（`_category_lookup` → `/answer?q=<english>`），但「超声刀」不在词表里，
    所以它从没被这条通道接过。现在两条通道并存：**有产品码映射的品类先落器械列表**（`/code?name=`），
    没有映射的（起搏器、支架）继续走 `/answer` 的翻译通道。所以产品码跳转必须排在前面。
    """
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "lookup_product_codes" in source
    # 参数名必须是 `code`（`code_view(code: str = Query(""))`）。写成 `name=` 时，空码会让路由
    # 303 到 /areas——看起来命中，实际是领域总览。这个错误真实发生过，所以用断言钉住。
    assert "/code?code=" in source
    assert "/code?name=" not in source
    # 第 328 轮给 code_view 加了 from_category（记录「用户其实搜的是品类」），参数名仍然是 `code`。
    assert 'def code_view(code: str = Query("", max_length=16),' in source
    assert (source.index("lookup_product_codes")
            < source.index("lookup_category as _category_lookup")), "产品码跳转必须在 /answer 通道之前"
    # 旧的翻译通道不能被顶掉：起搏器/支架这类没有产品码的品类仍然依赖它
    assert "/answer?q={quote(_cats[0]" in source
