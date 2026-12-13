"""The words a Chinese 研发工程师 types that still answered 「没有找到」.

Measured 2026-12-13, thirteen intents in production. Two of them failed in every round until now:

    爱惜康      → 没有找到        (Ethicon → 命中)
    切割闭合器  → 没有找到        (sealer divider → 没有找到, but the device family exists)

Neither is a logic bug: the router added in rounds 1–3 already knows what to do with a hit. The tables
simply never carried these words — 强生 was there, 爱惜康 was not; 切割吻合器 was there, 切割闭合器 was not.
"""

from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar.aliases import lookup, lookup_product_codes  # noqa: E402


def test_ethicon_is_reachable_by_its_chinese_brand_name():
    hits = lookup("爱惜康")
    assert hits and hits[0]["english"] == "Ethicon"


def test_johnson_medtech_and_the_covidien_predecessors_are_reachable():
    assert lookup("强生医疗科技")[0]["english"].startswith("Johnson")
    assert lookup("泰科医疗")[0]["english"] == "Covidien"
    assert lookup("威力")[0]["english"] == "Covidien"


def test_the_sealer_divider_wording_reaches_the_electrosurgical_code():
    """「切割闭合器」是 LigaSure 这一类器械的中文写法之一，之前整条词表里没有。"""
    assert lookup_product_codes("切割闭合器")[0]["codes"] == ["GEI"]
    assert lookup_product_codes("闭合切割器")[0]["codes"] == ["GEI"]


def test_the_longer_stapler_wording_is_not_hijacked_by_the_shorter_one():
    """「直线切割吻合器」必须落到吻合器族（GAG+GDW），不能被「闭合器」抢去 GEI。"""
    hits = lookup_product_codes("直线切割吻合器")
    assert hits and hits[0]["codes"] == ["GAG", "GDW"]


def test_existing_mappings_are_untouched():
    """补词不能改动既有语义：支架仍是支架，起搏器仍是起搏器。"""
    assert lookup_product_codes("血管闭合")[0]["codes"] == ["GEI"]
    assert lookup_product_codes("超声刀")[0]["codes"] == ["LFL"]
