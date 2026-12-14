"""#571 — every spec value on the page must carry its unit, its section and its source sentence.

Before round 352 the 「厂家自己写的规格」 table showed only `7 mm` inside a span whose `title` held the
sentence: a reader on a touch screen (or one who does not hover) saw a number, a unit, and no idea which
section of the 510(k) it came from. The JS payload for K212301 said:

    量 length · 20 条 · 100%   →  7 mm、5 mm、13 cm …（title="…coagulate … 7 mm in diameter…"）
    另有 8 条（没有入口）

Round 352 renders each value with its section (indications / device_description / …) and its sentence as
visible text, and puts the remainder in a <details> block instead of a dead 「另有 N 条」.
"""

from __future__ import annotations

import pathlib
import sys
from types import SimpleNamespace

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

pages = pytest.importorskip("medradar.radar.pages")


def _summary():
    return SimpleNamespace(
        gap=None, text_source="文本", text_chars=17953,
        decision_date="2021-11-15", decision_code="SESE", date_received="2021-07-23",
        index_device_name=None, index_applicant=None,
        sections={"indications": "The device can be used to coagulate isolated vessels up to 7 mm in diameter."},
    )


def _specs() -> dict:
    items = [
        {"value": "7", "unit": "mm", "quantity": "diameter", "section": "indications",
         "sentence": "The device can be used to coagulate isolated vessels up to and including 7 mm in diameter."},
        {"value": "13", "unit": "cm", "quantity": "length", "section": "device_description",
         "sentence": "The SonicisionTm 7 13 cm device is also indicated for use in ENT procedures."},
    ]
    return {
        "count": 2, "rejected_implausible": 0,
        "by_quantity": {"diameter": [items[0]], "length": [items[1]]},
        "document_sections": ["indications", "device_description"],
    }


def test_each_value_shows_its_section_and_sentence_as_text():
    page = pages._clearance_block("K212301", _summary(), _specs())
    assert "7 mm" in page and "13 cm" in page
    assert "indications" in page, "每条值要能看出它来自哪一节"
    assert "coagulate isolated vessels up to and including 7 mm in diameter" in page
    assert "13 cm device is also indicated" in page


def test_the_remainder_is_reachable_instead_of_a_dead_count():
    specs = _specs()
    extra = [{"value": str(i), "unit": "mm", "quantity": "length", "section": "device_description",
              "sentence": f"sentence {i}"} for i in range(14)]
    specs["by_quantity"]["length"] = specs["by_quantity"]["length"] + extra
    specs["count"] = len(specs["by_quantity"]["length"]) + 1
    page = pages._clearance_block("K212301", _summary(), specs)
    assert "<details>" in page, "另外的条目必须能展开，不能只有一句「另有 N 条」"
    assert "sentence 13" in page


def test_the_template_does_not_put_the_sentence_only_in_a_title():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "def _spec_item(item: dict[str, Any]) -> str:" in source
    assert "item.get(\"sentence\")" in source
    assert "item.get(\"section\")" in source


def test_the_offset_is_the_value_position_in_the_section_text():
    from medradar.radar.specs import extract_parameters

    text = ("The device can be used to coagulate isolated vessels up to and including 7 mm in diameter, "
            "using the minimum mode.")
    param = [p for p in extract_parameters(text) if p.value == "7"][0]
    assert param.offset == text.index("7 mm")
    assert param.to_dict()["offset"] == param.offset


def test_the_page_shows_the_character_position():
    specs = _specs()
    specs["by_quantity"]["diameter"][0]["offset"] = 229
    page = pages._clearance_block("K212301", _summary(), specs)
    assert "正文第 229 字符" in page
