"""A category-level query must say which product codes it spans — and not silently answer half of it.

Measured 2026-12-13 on production, after round 1 of the 20-round track:

    超声刀   → /code?code=LFL  775 台 · brand list already shows HARMONIC 17 · Sonicision 22
    吻合器   → /code?code=GAG  318 台  — but GDW (可植入钉, 934 台) was never mentioned
    血管闭合 → /code?code=GEI  51,774 台

So the device list existed; what was missing was the sentence that connects the word the reader typed to
the keys FDA actually uses. 「吻合器」= GAG + GDW; answering with one code reports 318 devices for a
category that the register holds 1,252 of.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGES = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def test_the_code_page_takes_the_category_label_it_came_from():
    assert 'from_category: str = Query("", max_length=40)' in PAGES
    assert "def code_page(code: str, store: Any = None, from_category: str = \"\") -> str:" in PAGES
    assert "code_page(text, store, from_category=from_category)" in PAGES


def test_the_category_hop_carries_the_word_the_reader_typed():
    """没有这一句，页面只能说「产品码 GAG」，读者不知道它和自己搜的词是什么关系。"""
    assert "&from_category={quote(_label)}" in PAGES


def test_the_banner_is_rendered_not_merely_computed():
    """第一版定义了横幅却从没接进返回值——那种写法会静默地什么都不显示。"""
    assert "banner_html +" in PAGES
    assert re.search(r"return \(\s*banner_html \+\s*crumbs \+", PAGES), "横幅必须在返回体里"


def test_the_banner_lists_every_code_of_the_category_with_its_device_count():
    banner = PAGES[PAGES.index("banner_html = \"\""):PAGES.index("crumbs = _crumbs(")]
    assert "lookup_product_codes" in banner
    assert "code_stats" in banner and "devices" in banner
    # 当前页与其它码要区别对待：一个加粗标注「当前页」，其余给链接
    assert "· 当前页" in banner
    assert '/code?code={quote(_code)}' in banner


def test_the_banner_is_silent_for_a_single_code_category():
    """血管闭合只有一个码（GEI），不该出现「FDA 把它记成 1 个码」这种废话。"""
    banner = PAGES[PAGES.index("banner_html = \"\""):PAGES.index("crumbs = _crumbs(")]
    assert "if len(_spans) > 1:" in banner
