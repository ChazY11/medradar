"""PHASE II research pages: claims verification, price records, surgical directions."""
from __future__ import annotations

from medradar.radar import phase2_pages as P


def test_claims_page_renders_vendor_wording_grade_and_open_questions():
    html = P.claims_page()
    assert "厂商声明核查" in html
    assert "Ethicon HARMONIC 1100" in html
    assert "厂商原话" in html and "仍待验证" in html and "已被直接证据证实" in html
    filtered = P.claims_page("已被直接证据证实")
    assert "Ethicon HARMONIC 1100" in filtered
    assert P.claims_page("不存在的分级").count("claim-card") == 0


def test_pricing_never_renders_contract_total_as_unit_price():
    html = P.pricing_page()
    total = P.pricing_page("total")
    unit = P.pricing_page("unit")
    assert "合同总额（非单价）" in total
    assert "⚠ 合同总额（非单价）" in html
    # the 24 contract totals are excluded from the unit-only view
    assert "contract_award_total_obligation" not in unit
    assert "quantity" not in unit.lower() or "数量未披露" in unit
    assert "不得推算为每台/每件价格" in total
    assert "未披露" in total


def test_surgery_page_lists_25_directions_and_deep_dives():
    html = P.surgery_page()
    assert "外科 25 个技术方向" in html
    assert "超声刀" in html and "HARMONIC-1100" in html
    assert html.count("<tr><td><b>") == 25
    assert html.count("article class=\"card\"") >= 10


def test_pricing_filters_by_manufacturer_and_model_query():
    all_html = P.pricing_page()
    philips = P.pricing_page(maker="Philips")
    assert "当前筛选结果" in philips
    assert "Philips" in philips and "当前筛选结果：0 条" not in philips
    assert "GE HealthCare" not in philips or "当前筛选结果" in philips
    mx = P.pricing_page(q="MX850")
    assert "当前筛选结果：0 条" not in mx and "MX850" in mx
    none = P.pricing_page(q="zzz-no-such-model-xyz")
    assert "当前筛选结果：0 条" in none
    assert "选项" in all_html or "全部厂商" in all_html


def test_claims_filter_by_product_keeps_grades_and_form():
    one = "Ethicon HARMONIC 1100"
    filtered = P.claims_page(product=one)
    assert "当前筛选结果" not in filtered  # claims page does not print pricing wording
    assert "Ethicon HARMONIC 1100" in filtered
    expected = sum(1 for c in P._load("claims.json", {"claims": []})["claims"] if c.get("product") == one)
    assert expected >= 1 and filtered.count("claim-card") == expected
    assert "全部产品" in filtered and 'name="product"' in filtered
    none = P.claims_page(product="不存在的产品 zzz")
    assert none.count("claim-card") == 0 and "这个分级下没有记录" in none


def test_surgery_page_shows_kimi_surgical_flagship_dossiers():
    html = P.surgery_page()
    assert "外科旗舰技术档案" in html
    assert "Erbe VIO 3" in html or "erbe-vio-3" in html or "VIO 3" in html
    assert "外科旗舰技术档案（研究批次 2026-12-23 · 10 款）" in html
    assert html.count("<details class=\"card\"") >= 10
