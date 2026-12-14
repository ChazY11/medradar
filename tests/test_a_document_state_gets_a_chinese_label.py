"""R26: 研究记录页里的 `fda_document.text_state` 给中文标签 + 保留英文原文.

2026-12-14 生产：`/research/P010015` 的「监管依据」一节写「已归档 FDA 文件（状态 needs_ocr，正文 0 字）」。
`needs_ocr` 是库里的裸枚举，中文句子里直接出现，读者第一眼读不懂。
实测生产取值：extracted 319 · letter 53 · garbled_encoding 5 · needs_ocr 1 · no_summary 1。
"""
from __future__ import annotations

import sys

sys.path.insert(0, ".")
from medradar.radar.research import text_state_label  # noqa: E402


def test_the_five_states_seen_in_production_get_a_chinese_label():
    assert text_state_label("needs_ocr") == "需 OCR 识别（needs_ocr）"
    assert text_state_label("extracted") == "已抽取正文（extracted）"
    assert text_state_label("letter") == "决定函（无摘要）（letter）"
    assert text_state_label("garbled_encoding") == "编码损坏（garbled_encoding）"
    assert text_state_label("no_summary") == "无摘要（no_summary）"


def test_the_english_original_stays_searchable():
    for value in ("needs_ocr", "extracted", "letter"):
        assert value in text_state_label(value)


def test_an_unknown_value_is_returned_verbatim_without_inventing_a_name():
    assert text_state_label("something_new") == "something_new"
    assert text_state_label("") == ""
    assert text_state_label(None) == ""


def test_an_already_stored_report_gets_the_label_at_render_time():
    """research_report.sections 是生成时存下的 JSON —— 改生成器只在下次生成时生效。
    生产那 402 条里已有的「状态 needs_ocr」要在渲染这一层替换。"""
    from medradar.radar.research_pages import _localise_state
    assert (_localise_state("已归档 FDA 文件（状态 needs_ocr，正文 0 字）")
            == "已归档 FDA 文件（状态 需 OCR 识别（needs_ocr），正文 0 字）")
    assert _localise_state("状态 extracted") == "状态 已抽取正文（extracted）"


def test_it_only_replaces_the_state_phrase_not_every_occurrence():
    from medradar.radar.research_pages import _localise_state
    text = "这段讲 needs_ocr 是什么工具"
    assert _localise_state(text) == text
