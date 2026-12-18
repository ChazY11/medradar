"""SHOWCASE-001 Research Center editorial and no-JavaScript contracts."""
from __future__ import annotations

import json
import re
from pathlib import Path

from medradar.radar import library_experience as experience
from medradar.radar import library_pages as lp


ROOT = lp.DEFAULT_ROOT
MANIFEST = lp.load_manifest()
REPORTS = {report["id"]: report for report in MANIFEST["reports"]}


def test_real_index_is_editorial_and_complete():
    body = lp.index_body()
    assert body.count('class="report-item"') == 36
    assert body.count('data-track-group=') == 4
    for needle in ["旗舰研究专题", "近期发布", "研究方法及证据说明", "企业筛选", "阅读旗舰报告"]:
        assert needle in body
    assert body.index("旗舰研究专题") < body.index("近期发布") < body.index("研究目录")
    assert 'download="MedRadar_D01_Research.pdf"' in body


def test_filtered_index_suppresses_unrelated_editorial_recommendations():
    body = lp.index_body(q="K262393 Voluson")
    assert "Voluson" in body
    assert 'href="/library/B01"' not in body
    assert 'class="mr-library__recent"' not in body
    assert 'name="tech"' not in body or body.index('name="tech"') < body.index("</form>")


def test_real_contributors_and_quality_are_not_rewritten():
    d01 = lp.report_body(report_id="D01")
    a01 = lp.report_body(report_id="A01")
    b10 = lp.report_body(report_id="B10")
    assert "Kimi Agent 001-D" in d01
    assert "HERMES 补研" in a01 and "Kimi Agent 001-A (index only)" in a01
    assert "证据待核验" in d01 and "已独立证据核验" not in d01
    assert "missing_method" in b10 and "方法字段缺失" in b10
    assert "source_link_check_pending" in b10


def test_mobile_toc_starts_closed_and_core_actions_need_no_javascript():
    body = lp.report_body(report_id="D01")
    mobile = re.search(r'<details class="mr-library__mobile-toc"([^>]*)>', body)
    assert mobile is not None and "open" not in mobile.group(1)
    assert '<button class="mr-library__text-button" type="button" data-copy-link hidden>' in body
    assert 'class="mr-library__progress" hidden' in body
    assert 'href="#mr-report-top"' in body
    assert 'download="MedRadar_D01_Research.pdf"' in body
    assert body.count('data-image-zoom') >= 1
    assert 'role="region" aria-label="数据表格，可横向滚动" tabindex="0"' in body
    assert '<script src=' not in body and "<link" not in body


def test_every_real_report_has_reading_fallbacks_and_pdf():
    for rid, report in REPORTS.items():
        body = lp.report_body(report_id=rid)
        assert body is not None, rid
        assert str(report["title"]) in body.replace("&amp;", "&"), rid
        assert f'/library/assets/pdf/{rid}.pdf' in body, rid
        assert 'class="mr-library__mobile-toc"' in body, rid
        assert 'id="limitations"' in body and 'id="evidence"' in body, rid
        fragment = (ROOT / report["html"]).read_text(encoding="utf-8")
        assert body.count('class="mr-library__figure"') == len(re.findall(r"<p>\s*<img\b", fragment)), rid
        assert body.count('class="mr-library__table-wrap"') >= len(re.findall(r"<table\b", fragment)), rid


def test_source_links_preserve_reading_position_in_a_new_tab():
    body = lp.report_body(report_id="D01")
    assert 'target="_blank" rel="noopener noreferrer"' in body
    assert "data-return-reading" in body
    assert "返回上次阅读位置" in body


def test_scoped_assets_have_no_global_theme_or_network_dependencies():
    css = experience.LIBRARY_CSS
    js = experience.LIBRARY_JS
    assert "@import" not in css and "url(" not in css
    assert not re.search(r"(^|\})\s*(?:html|body|:root)\s*\{", css)
    assert "fetch(" not in js and "XMLHttpRequest" not in js
    assert "IntersectionObserver" not in js
    assert "prefers-reduced-motion" in css and "prefers-reduced-motion" in js
    assert "env(safe-area-inset-bottom)" in css


def test_manifest_source_files_remain_inputs_not_generated_outputs():
    manifest_path = ROOT / "manifest.json"
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert raw["schema"] == "medradar.research_library.v1"
    assert [r["id"] for r in raw["reports"]] == list(REPORTS)
    assert Path(lp.__file__).name == "library_pages.py"
