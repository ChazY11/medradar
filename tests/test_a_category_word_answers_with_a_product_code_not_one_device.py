"""A category word must answer with a category — not with whichever device happens to contain the word.

Founder directive CONVERGENCE-001 §五.B, measured 2026-12-14 on production:

    /search?q=起搏器  →  /answer?q=pacemaker          (a term, not a category)
    /device?q=起搏器  →  External Pacemaker Analyzer   (an analyzer — not a pacemaker)
    /device?q=呼吸机  →  Ventilator Tubing             (tubing — not a ventilator)
    /device?q=血糖仪  →  GLUCOCARD Vital Blood Glucose Meter  (one product, not the class)

The three families were in `CATEGORY_ALIASES` (Chinese → English) but not in `CATEGORY_PRODUCT_CODES`
(English → FDA product codes), so the product-code hop never fired and the English phrase went to the
term lane / a fuzzy device hit.

Codes taken from `product_code_class` in the reference DB, primary first:
    ventilator     CBK MNS MNT BZD BTL BTM LSZ
    pacemaker      DXY DTE JOQ DRO DTB
    glucose meter  NBW MDS
"""

from __future__ import annotations

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

aliases = pytest.importorskip("medradar.radar.aliases")


@pytest.mark.parametrize("word,primary", [("呼吸机", "CBK"), ("起搏器", "DXY"), ("血糖仪", "NBW")])
def test_the_category_word_resolves_to_its_primary_fda_code(word: str, primary: str):
    hits = aliases.lookup_product_codes(word)
    assert hits, f"{word} 没有产品码——品类查询会退回成一台器械"
    assert hits[0]["codes"][0] == primary
    assert hits[0]["label"] == word


@pytest.mark.parametrize("english,primary", [("ventilator", "CBK"), ("pacemaker", "DXY"),
                                             ("glucose meter", "NBW")])
def test_the_english_category_word_also_resolves(english: str, primary: str):
    hits = aliases.lookup_product_codes(english)
    assert hits and hits[0]["codes"][0] == primary


def test_the_ventilator_family_carries_the_whole_class_not_one_code():
    codes = aliases.lookup_product_codes("呼吸机")[0]["codes"]
    for code in ("CBK", "MNS", "MNT", "BZD", "BTL", "BTM", "LSZ"):
        assert code in codes, f"{code} 不在呼吸机产品码里"


def test_the_pacemaker_family_includes_the_implantable_generator_first():
    """植入式脉冲发生器（DXY）是读者输入「起搏器」时最可能想看的那一个。"""
    codes = aliases.lookup_product_codes("起搏器")[0]["codes"]
    assert codes[0] == "DXY"
    assert {"DTE", "JOQ", "DRO", "DTB"} <= set(codes)


def test_the_device_entrance_hops_to_the_code_page_before_any_name_match():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    hop = source.index("device_page@category_hop")
    # 这个跳转必须在 build_view / render 之前（先按品类回答，再谈名字匹配）
    assert hop < source.index("def render()", hop), "品类跳转必须早于渲染"
    assert "/code?code=" in source[hop:hop + 900]


def test_the_search_entrance_checks_product_codes_before_the_category_translation():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert source.index("lookup_product_codes as _product_codes") < source.index(
        "lookup_category as _category_lookup")


def test_the_three_families_are_in_the_source_even_without_fastapi():
    """离线套件没有 fastapi，medradar.radar 整包导入不了；这条按源码核对，哪儿都能跑。"""
    src = (ROOT / "medradar" / "radar" / "aliases.py").read_text(encoding="utf-8")
    assert '("ventilator", "呼吸机", ("CBK", "MNS", "MNT", "BZD", "BTL", "BTM", "LSZ")' in src
    assert '("pacemaker", "起搏器", ("DXY", "DTE", "JOQ", "DRO", "DTB")' in src
    assert '("glucose meter", "血糖仪", ("NBW", "MDS")' in src
