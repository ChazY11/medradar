"""ONE FACT ONE CLICK-001: one primary evidence entry per fact, direct original link, mobile cards."""
from __future__ import annotations

import re

from medradar.radar import flagship_pages as fp


def _mx_data():
    return {"title_zh": "Philips IntelliVue MX850 床旁患者监护仪", "title_en": "Philips IntelliVue MX850",
            "identity": {"manufacturer": "Philips Medizin Systeme Böblingen GmbH"}}


def test_claim_primary_link_pdf_page_and_web_label():
    mx = _mx_data()
    web = {"primary_source_url": "https://acc.philips.no/healthcare/product/HC866470",
           "source_type": "official_product_page", "source_title_zh": "飞利浦 IntelliVue MX850 官方产品页（规格区）",
           "section": "Specifications — Display size / Display resolution / Display type"}
    link = fp._primary_evidence_link(web, mx, "显示屏")
    assert 'class="fp-ev-primary"' in link and 'target="_blank"' in link and 'rel="noopener noreferrer"' in link
    assert "查看飞利浦官方规格 ↗" in link and "#page=" not in link
    ifu = {"primary_source_url": "https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030C.pdf",
           "source_type": "ifu", "source_title_zh": "FDA 批准的 FARAWAVE 使用说明书（IFU）",
           "page_number": 1, "section": "Device label / cover"}
    link2 = fp._primary_evidence_link(ifu, {"title_zh": "FARAWAVE 1.0"}, "型号/REF")
    assert 'href="https://www.accessdata.fda.gov/cdrh_docs/pdf23/P230030C.pdf#page=1"' in link2
    assert "查看FDA 原始文件 · 第1页 ↗" in link2
    patent = {"primary_source_url": "https://patents.google.com/patent/US1", "source_type": "patent",
              "figure_number": "3"}
    link3 = fp._primary_evidence_link(patent, {}, "专利技术")
    assert "查看专利原文 · 图3 ↗" in link3 and "#page=" not in link3
    table = {"primary_source_url": "https://example.org/paper", "source_type": "pubmed",
             "table_number": "2"}
    assert "查看论文原文 · Table 2 ↗" in fp._primary_evidence_link(table, {}, "临床结果")


def test_secondary_sources_and_internal_ids_stay_in_details():
    item = {"primary_source_url": "https://acc.philips.no/healthcare/product/HC866470",
            "source_type": "official_product_page", "primary_source_id": "X03",
            "source_title_zh": "飞利浦 IntelliVue MX850 官方产品页（规格区）",
            "evidence_grade": "C (official product page) / A (UDI description)",
            "status": "fact (vendor)", "chinese_explanation": "官方规格区明确 1920×1080。",
            "original_excerpt": "Display resolution: 1920 x 1080",
            "secondary_sources": [{"source_id": "X01", "url": "https://api.fda.gov/device/udi.json?search=x",
                                   "section": "device_description", "excerpt": "optically-bonded 22 inch"}],
            "source_ids": ["X01", "X03"]}
    primary = fp._primary_evidence_link(item, _mx_data(), "显示屏")
    details = fp._evidence_details(item, {"sources": [{"id": "X01", "title": "openFDA UDI",
                                                       "url": "https://api.fda.gov/device/udi.json?search=x"}]}, "显示屏")
    assert "X01" not in primary and "X03" not in primary
    assert "更多依据与说明" in details and "查看辅助来源" in details
    assert "证据等级：C 级" in details and "厂商声明（待独立核实）" in details
    assert "fact (vendor)" not in details and "unknown" not in details
    assert "原文摘录" in details and "中文说明" in details and "X01" in details


def test_farawave_and_mx850_pages_render_primary_links_and_mobile_cards():
    mx = fp.generic_product_html("06-INTELLIVUE-MX850")
    assert "fp-param-table" in mx and 'data-label="原始依据"' in mx and 'data-label="公开值"' in mx
    assert "fp-ev-primary" in mx and "fp-ev-more" in mx
    assert '<details class="fp-fact"><summary>查看证据' not in mx
    assert "setDepth((_m && ['brief','study','all'].indexOf(_m)>=0)?_m:'brief')" in fp.product_html(fp._load("FARAWAVE-01"))
    fara = fp._specs_table(fp._load("FARAWAVE-01"))
    assert "fp-param-table" in fara and "fp-spec-row" in fara and "fp-ev-primary" in fara
    assert "X01" not in fara or "更多依据" in fara


def test_generic_flagship_has_unified_sections_and_default_brief_depth():
    mx = fp.generic_product_html("06-INTELLIVUE-MX850")
    for label in ("产品概览", "核心参数", "产品结构", "技术原理", "临床证据", "监管与安全",
                  "相关论文", "专利技术", "竞品对比", "原始文件", "未公开信息"):
        assert label in mx, label
    for sid in ("fp-overview", "fp-specs", "fp-components", "fp-principle", "fp-clinical",
                "fp-regulatory", "fp-safety", "fp-papers", "fp-patents", "fp-competitors",
                "fp-research", "fp-unknowns", "fp-evidence"):
        assert 'id="' + sid + '"' in mx, sid
    assert 'data-gdepth="brief"' in mx and 'data-gdepth="all"' in mx
    assert "secs.forEach(function(s){s.hidden=(mode!==\"all\"&&core.indexOf(s.id)<0);});" in mx
    assert 'set(m==="all"?"all":"brief");' in mx
