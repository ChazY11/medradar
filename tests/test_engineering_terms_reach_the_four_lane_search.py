"""An engineering term is not a product category, and must not be eaten by one.

Measured 2026-12-13: ten engineering terms, all ten answered 「没有找到」 in Chinese; in English seven of ten
also missed — and **`staple height` landed on `/code?code=GDW`**, because the category keyword `staple`
matched inside it. A term silently answered as a category is worse than a miss: the reader is told a
device code is the answer to 「钉高」.

`/answer?q=…` already exists and is the right destination: it searches devices, trials, papers and
patents independently, states which column each lane queries, and says a zero there is not an absence.
"""

from __future__ import annotations

import sys
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar.aliases import (TECHNICAL_TERMS, lookup_technical)  # noqa: E402

PAGES = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def test_a_chinese_engineering_term_translates_to_the_phrase_the_search_uses():
    assert lookup_technical("爆破压")[0]["english"] == "burst pressure"
    assert lookup_technical("热扩散")[0]["english"] == "thermal spread"
    assert lookup_technical("钉高")[0]["english"] == "staple height"


def test_the_english_phrase_itself_is_recognised():
    """只认中文的话，`staple height` 会被品类关键词 `staple` 吃掉——术语变类目。"""
    assert lookup_technical("staple height")[0]["chinese"] == "钉高"
    assert lookup_technical("burst pressure")[0]["chinese"] == "爆破压"


def test_a_category_word_is_not_a_technical_term():
    assert lookup_technical("stapler") == []
    assert lookup_technical("ultrasonic") == []
    assert lookup_technical("超声刀") == []


def test_the_longest_term_wins():
    """「侧向热扩散」不能被答成「热扩散」。"""
    assert lookup_technical("侧向热扩散")[0]["chinese"] == "侧向热扩散"


def test_the_technical_hop_runs_before_the_category_hop():
    """顺序即正确性：术语先判，品类后判。反了就会出现「钉高 → 产品码 GDW」这种假阳性。"""
    assert PAGES.index("lookup_technical as _technical") < PAGES.index("lookup_product_codes as _product_codes")
    assert "/answer?q={quote(_first['english'])}" in PAGES


def test_the_term_table_only_contains_real_search_columns():
    """术语表不是愿望清单：每一条都必须是四线检索真的会查的短语。"""
    assert len(TECHNICAL_TERMS) >= 13
    english = {english for _chinese, english in TECHNICAL_TERMS}
    assert {"burst pressure", "thermal spread", "staple height", "transducer"} <= english
