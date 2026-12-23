"""PHASE II flagship index optimization (2026-12-23): pagination, working categories for all 213
products, sort order, and the Kimi 11/12 report PDFs."""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from medradar.radar import flagship_pages as F


def _grid_count(html: str) -> int:
    m = re.search(r'<div class="fp-index-grid">(.*?)</div>\s*(?:<nav class="fp-chips fp-pager"|<div class="fp-focusbox")', html, re.S)
    return m.group(1).count("<article ") if m else -1


def test_index_default_all_rows_and_page_one_has_24_cards():
    everything = F.index_html()
    assert 'aria-label="旗舰档案分页"' not in everything
    page1 = F.index_html("", "", 1)
    assert "第 1 / 9 页" in page1
    assert _grid_count(page1) == 24
    page2 = F.index_html("", "", 2)
    assert "第 2 / 9 页" in page2 and page2 != page1
    assert _grid_count(page2) == 24
    page9 = F.index_html("", "", 9)
    assert "第 9 / 9 页" in page9
    assert 0 < _grid_count(page9) <= 24
    q = F.index_html("", "骨科", 1)
    assert "cat=" in q and "page=2" in q


def test_category_chips_now_reach_the_fleet_batch():
    html = F.index_html("", "骨科", 1)
    assert "当前匹配 <b>31</b>" in html
    assert _grid_count(html) == 24  # 31 matched, 24 on page 1
    assert "骨科 <b>31</b>" in html
    c = Counter()
    for r in F._portfolio():
        fid = str(r.get("file") or "")
        data = F._load(fid) or {}
        pkg = F._pkg(fid) or {}
        ident = F._identity(data) if isinstance(data, dict) else {}
        if not ident and isinstance(pkg.get("identity"), dict):
            ident = pkg.get("identity") or {}
        c[F.category_for(fid, ident)] += 1
    assert sum(c.values()) == len(F._portfolio())
    assert c.get("骨科", 0) == 31 and c.get("心血管", 0) >= 15
    assert c.get("医疗器械", 0) == 0 and c.get("其他", 0) <= 10


def test_unknown_category_is_an_honest_empty_state():
    html = F.index_html("", "不存在的领域zzz", 1)
    assert "未找到匹配的旗舰产品" in html


def test_sort_name_changes_order_and_keeps_query():
    default = F.index_html("", "", 1)
    named = F.index_html("", "", 1, "name")
    assert named != default
    assert "sort=name" in named and "sort=photo" in named


def test_kimi_new_flagships_have_report_pdfs():
    root = Path(__file__).resolve().parents[1]
    for name, slug in (("11-GE-B125M", "ge-b125m"), ("12-PHILIPS-MX430", "philips-mx430")):
        p = root / "docs" / "flagship-001" / name / (slug + "-report.pdf")
        assert p.is_file() and p.stat().st_size > 15000, p
        assert p.read_bytes()[:5] == b"%PDF-"
    html = F.generic_product_html("11-GE-B125M")
    assert "/flagship/ge-b125m/report.pdf" in html


def test_new_kimi_flagships_are_on_index_page_one():
    p1 = F.index_html("", "", 1)
    assert "/flagship/ge-b125m" in p1
    assert "/flagship/philips-mx430" in p1
    # 13 is still 研究更新中 — its card is on page 1 without a link
    assert "MINDRAY" in p1.upper() or "ePM10" in p1 or "EPM10" in p1.upper()
    order = [r.get("file") for r in F._portfolio()]
    assert order.index("11-GE-B125M") < order.index("4dm-k260879")


def test_detail_page_category_matches_index_category_for_fleet():
    html = F.generic_product_html("clearsafe-closed-k261041")
    assert "产品类别</dt><dd>通用器械" in html and "旗舰技术档案 · 通用器械" in html


def test_detail_has_related_flagships_in_same_category():
    html = F.generic_product_html("clearsafe-closed-k261041")
    assert "fp-related" in html and "同领域其他旗舰档案" in html
    assert "领域：通用器械" in html
    assert html.count('href="/flagship/') >= 5


def test_detail_shows_all_approved_media_images():
    html = F.generic_product_html("dexcom-g7-continuous-glucose-monitoring-k261402")
    assert "fp-gallery-thumbs" in html
    assert html.count("/flagship/assets/media/dexcom-g7-continuous-glucose-monitoring-k261402/") >= 2
    one = F.generic_product_html("clearsafe-closed-k261041")
    assert "fp-gallery-thumbs" not in one
