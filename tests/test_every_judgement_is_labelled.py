r"""Every judgement is labelled, and what cannot be verified goes into 还不知道的.

Founder rule 5: 每条判断标「分析判断」或「推断」，并给依据；不能证实的地方写进「还不知道的」.

Round 377. The brief carried a title, a 25-character summary and an importance score, and **no judgement at all** -
nothing on the page said what any of it meant for a reader. The model call now also asks for two fields:

    why      40 汉字以内，这条为什么值得一类研发人员知道；必须能指回标题或摘要里的字
    unknown  30 汉字以内，要判断影响还缺什么；从标题就能确定时留空

Both are rendered with their own label, and the analysis line carries its own caveat - 「依据是标题与来源摘要，不是原文
全文」 - because the model never sees the filing, only the headline. That caveat is the 依据 the founder's rule asks for.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _collector():
    spec = importlib.util.spec_from_file_location(
        "daily_collect_for_analysis_test", ROOT / "tools" / "daily_collect.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _item(**extra) -> dict:
    base = {"kind": "merger", "title": "T", "summary": "S", "importance": 4,
            "sources": [{"name": "S", "url": "https://x"}], "published_raw": "d",
            "also_reported_by": []}
    base.update(extra)
    return base


def test_the_page_labels_an_analysis_as_an_analysis():
    html = daily._item(_item(analysis="这条意味着什么"))
    assert "分析判断" in html
    assert "编辑推断" in html
    assert "不是原文全文" in html


def test_a_gap_is_printed_as_a_gap():
    html = daily._item(_item(unknown="未披露交易金额"))
    assert "还不知道的" in html
    assert "未披露交易金额" in html


def test_an_item_without_a_judgement_carries_neither_label():
    """The labels must not appear on rows the model did not score, or they stop meaning anything."""
    html = daily._item(_item())
    assert "分析判断" not in html
    assert "还不知道的" not in html


def test_the_model_is_asked_for_both_fields():
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    assert '"why"' in source
    assert '"unknown"' in source
    assert "分析判断" in source, "the instruction should name the label the field becomes"


def test_an_answer_is_kept_in_its_own_key_not_folded_into_the_summary():
    """A reader must be able to tell a reported fact from the editor's inference, so they cannot share a field."""
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    body = source[source.index("def enrich_with_llm"):]
    assert 'target["analysis"]' in body
    assert 'target["unknown"]' in body
    assert 'target["summary"] = before' not in body


def test_the_instruction_forbids_inventing_the_reason():
    source = (ROOT / "tools" / "daily_collect.py").read_text(encoding="utf-8")
    start = source.index("def enrich_with_llm")
    rest = source[start + 10:]
    end = start + 10 + rest.index("\ndef ") if "\ndef " in rest else len(source)
    body = source[start:end]
    assert "不能引入标题没有的公司、数字或监管程序" in body
    assert len(body) > 500, "the slice must actually contain the function"
