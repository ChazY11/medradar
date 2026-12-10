"""设备页两块证据 HTML：级别分开、0 也写出来、缺数据不 500。

ENG-241 的背景：生产设备页实测 `官方文件段落 × 0 · 标题级直接研究 × 0`——
`build()` 已经算出 `official` 与 `papers[..].direct`，但 `pages.py` 不读这两个字段，
所以 Level A/B 只存在于 CLI 视图里。这个模块先把 HTML 做成可单测的纯函数。
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from medradar.radar import device_evidence_html as view  # noqa: E402


def _timeline(official=None, direct=None):
    class _History:
        def __init__(self, rows):
            self.direct = rows

    class _Timeline:
        pass

    timeline = _Timeline()
    timeline.official = official or {}
    timeline.papers = {"udi:1": _History(direct or [])}
    return timeline


def test_level_a_block_carries_level_span_and_snippet():
    html = view.render_official_sections({"P230030": [{
        "section_name": "principles_of_operation", "char_start": 5618, "char_end": 17311,
        "snippet": "AGENT DCB provides mechanical expansion", "evidence_level": "A",
        "evidence_basis": "FDA PMA SSED 原文"}]})
    assert "官方文件段落（Level A）" in html
    assert "[A]" in html and "principles_of_operation" in html
    assert "5618-17311" in html, "字符区间是读者核对的唯一坐标"
    assert "mechanical expansion" in html


def test_level_a_is_silent_when_there_is_nothing():
    assert view.render_official_sections({}) == ""


def test_level_b_writes_an_honest_zero():
    html = view.render_direct_papers([])
    assert "标题级直接研究（Level B）" in html
    assert "0 篇" in html, "这一档为 0 也是信息，不能靠省略表达"


def test_level_b_links_pubmed_when_a_pmid_exists():
    html = view.render_direct_papers([{"year": "2026", "pmid": "41397490",
                                       "title": "Watchman FLX versus Amplatzer amulet"}])
    assert "pubmed.ncbi.nlm.nih.gov/41397490" in html
    assert "Watchman FLX versus Amplatzer amulet" in html


def test_the_two_levels_are_separate_headings_never_one_count():
    html = view.render_evidence_blocks(_timeline(
        official={"P1": [{"section_name": "device_description", "char_start": 1, "char_end": 9,
                          "snippet": "x" * 40, "evidence_level": "A"}]},
        direct=[{"year": "2026", "pmid": "1", "title": "t"}]))
    assert html.count("官方文件段落（Level A）") == 1
    assert html.count("标题级直接研究（Level B）") == 1
    assert "共" not in html, "两块不能合并出一个总数"


def test_a_timeline_without_the_new_fields_does_not_raise():
    class _Bare:
        pass

    html = view.render_evidence_blocks(_Bare())
    assert "标题级直接研究（Level B）" in html, "缺字段时 Level B 仍要如实写 0"
    assert "官方文件段落" not in html, "没有官方文件就整块不出现"


def test_html_is_escaped():
    html = view.render_direct_papers([{"year": "2026", "pmid": "1",
                                       "title": "<script>alert(1)</script>"}])
    assert "<script>" not in html, "论文标题来自外部，必须转义"
    assert "&lt;script&gt;" in html


def test_the_dossier_page_includes_the_two_evidence_blocks():
    """ENG-242：`pages.py` 的 device_dossier 必须把两块 HTML 放进页面。

    改前：生产 `/device?query=…` 里「官方文件段落 × 0 · 标题级直接研究 × 0」——
    数据算出来了，页面不读，功能等于不存在。
    """
    from medradar.radar import pages

    assert hasattr(pages, "_official_and_direct_html"), "页面必须有这个转发函数"

    class _Timeline:
        official = {"P230030": [{"section_name": "device_description", "char_start": 1,
                                 "char_end": 9, "snippet": "s" * 40, "evidence_level": "A"}]}
        papers = {}

    html = pages._official_and_direct_html(_Timeline())
    assert "官方文件段落（Level A）" in html
    assert "标题级直接研究（Level B）" in html


def test_the_helper_survives_a_timeline_without_the_new_fields():
    from medradar.radar import pages

    class _Bare:
        pass

    assert "Level B" in pages._official_and_direct_html(_Bare())


def test_the_not_found_page_still_shows_brand_level_evidence():
    """ENG-248：注册表没有的名字，不等于我们没有证据。

    FARAPULSE 在 UDI 里 0 行（按 FARAWAVE/FARADRIVE 注册），但库里有 10 条标题级研究。
    改前：页面只说「没有找到」；改后：把品牌级证据一并摆出来。
    """
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    marker = source.index("没有找到「{esc(query)}」")
    window = source[marker:marker + 2600]
    assert "brand_evidence" in window, "空结果页必须带上我们已有的品牌级证据"
    assert "_official_and_direct_html(timeline)" in window
