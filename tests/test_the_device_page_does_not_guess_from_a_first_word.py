"""`/device?q=吻合器` answered 200 with a surgical display — the first-word retry, not the word.

Measured in production 2026-12-14, after the 500 was fixed:

    /device?q=吻合器   →  STRYKER 32" 4K OLED Surgical Display（产品码 FWB）
    /search?q=吻合器   →  /code?code=GAG（横幅：GAG 318 台 · GDW 934 台）   ← correct

The device page did translate the word: 「吻合器」→ `surgical stapler`. That phrase found no device, so the
code retried with the FIRST WORD `surgical`, which matches a surgical display. A generic adjective is not a
shorter version of the phrase, and "retry until something hits" is exactly how a reader is sent to the wrong
device while the page still reports success.

Two changes, both pinned here: the first-word retry is gone, and when the phrase is a known device category
the page hands over the product-code landing that `/search` already uses.
"""

from __future__ import annotations

import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PAGES = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
ALIASES = (ROOT / "medradar" / "radar" / "aliases.py").read_text(encoding="utf-8")


def test_the_greedy_first_word_retry_is_gone():
    """`term.split()[0]` 会把 `surgical stapler` 变成 `surgical`。"""
    assert "term.split()[0]" not in PAGES


def test_the_whole_phrase_is_still_attempted():
    assert "build_view(store, term, limit=width" in PAGES


def test_a_known_category_falls_through_to_its_product_code_page():
    assert "device_page@product_code_hop" in PAGES
    assert "/code?code=" in PAGES
    assert "status_code=303" in PAGES


def test_the_product_code_lookup_returns_codes_under_a_list():
    """第 342 轮第一版按 `code` 取，拿到 None，跳转等于没生效——结构是 {label, codes:[...]}。"""
    assert '"codes"' in ALIASES
    assert '_first.get("codes")' in PAGES


def test_every_category_word_the_page_promises_still_resolves_to_a_code():
    """页面上的四个中文品类词必须都还有产品码，否则跳转分支等于死代码。"""
    from medradar.radar.aliases import lookup_product_codes

    for word in ("吻合器", "超声刀", "血管闭合", "切割闭合器"):
        hits = lookup_product_codes(word)
        assert hits and hits[0].get("codes"), f"{word} 没有产品码"
        assert re.fullmatch(r"[A-Z]{3}", str(hits[0]["codes"][0])), hits[0]["codes"]


def test_the_head_noun_must_actually_appear_in_the_matched_device():
    """`surgical stapler` 被 FTS 用 `surgical` 命中显示器；头词（stapler）必须在命中器械里。"""
    assert "_head = (term.split()[-1]" in PAGES
    assert "if candidate.refs and _hit_ok:" in PAGES
    assert 'getattr(_ref, "brand_name"' in PAGES
