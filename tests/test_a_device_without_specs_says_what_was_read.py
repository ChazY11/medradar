"""#571 / round 353 — a device with no numeric specs should say what was actually read.

Measured on production 2026-12-14, /device?q=K160176 (Signia Stapler):

    corpus510k/510k_summary_K160176.json   sections = ["device_names"]   (only the FDA cover letter, 3,939 chars)
    text search for number+unit            one hit: "Title 21, Parts 800 to 898" — a regulation number, not a spec
    page / question row:                   公开技术参数 · 我们没取到 · 摘要里没有带单位的数值

That last line reads as if extraction failed or values were dropped. The document itself carries no
parameter — it is the cover letter page. The row now names how many characters were read and which
sections exist, so a reader can tell "the document has none" from "we did not find any".
"""

from __future__ import annotations

import pathlib
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

questions = pytest.importorskip("medradar.radar.questions")


def _timeline(*, sections: dict, chars: int, specs: dict | None = None):
    summary = SimpleNamespace(
        sections=sections, text_chars=chars, decision_code=None, predicate=None,
        decision_date=None, index_device_name=None, index_applicant=None, gap=None,
    )
    return SimpleNamespace(
        clearances={"K160176": summary},
        official={"K160176": sections},
        specs=specs or {},
        materials={},
        areas={},
        field_specialty="",
    )


def _row(rows, question: str) -> dict:
    hit = [r for r in rows if r.get("question") == question]
    assert hit, f"缺少问题行：{question}"
    return hit[0]


def test_no_specs_names_how_much_text_was_read_and_which_sections():
    rows = questions.question_rows(_timeline(sections={"device_names": "Signia Stapler"},
                                             chars=3939),
                                   failures=None, trials=None, patents=None, papers=None)
    row = _row(rows, "公开技术参数")
    assert row["state"] == "我们没取到"
    assert "3,939" in row["why"], "要说出读了多少字，才知道不是没读"
    assert "device_names" in row["why"], "要说出有哪些章节"
    assert "不是被过滤掉的" in row["why"]


def test_with_specs_it_still_reports_the_count():
    timeline = _timeline(sections={"device_description": "x"}, chars=100,
                         specs={"K212301": {"count": 20, "by_quantity": {"diameter": []}}})
    rows = questions.question_rows(timeline, failures=None, trials=None, patents=None, papers=None)
    row = _row(rows, "公开技术参数")
    assert row["state"] == "有"
    assert "20" in row["why"]


def test_without_any_text_the_old_message_stays():
    timeline = SimpleNamespace(clearances={}, official={}, specs={}, materials={}, areas={},
                               field_specialty="")
    rows = questions.question_rows(timeline, failures=None, trials=None, patents=None, papers=None)
    row = _row(rows, "公开技术参数")
    assert row["why"] == "摘要里没有带单位的数值"


def test_sections_in_clearances_count_even_when_official_is_empty():
    """实测部署后：`official` 为空、章节只在 `clearances[*].sections` 里——新措辞必须照样出现。"""
    summary = SimpleNamespace(sections={"device_names": "Signia Stapler"}, text_chars=3939,
                              decision_code=None, predicate=None)
    timeline = SimpleNamespace(clearances={"K160176": summary}, official={}, specs={},
                               materials={}, areas={}, field_specialty="")
    rows = questions.question_rows(timeline, failures=None, trials=None, patents=None, papers=None)
    row = _row(rows, "公开技术参数")
    assert "3,939" in row["why"] and "device_names" in row["why"]
