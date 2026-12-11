"""R99: the headings were numbered and upper-case, and the matcher refused both.

R98 measured P160042 at 77,784 characters with **0 sections** and found the line:

```
Expedited Access Pathway (EAP): No II. INDICATIONS FOR USE
```

Three reasons it was missed, each now covered:

1. numbering stripped only `3.` / `a)` / `•`, not `II.` or `4.2`;
2. the heading was not at line start;
3. the heading is upper-case while the variants are lower-case (the matcher lowercases the line, so this one was fine).

Measured after the fix: P160042 0 -> 4 sections, P200015 1 -> 6, P170002 0 -> 6, P190002 still 0 (a form not yet covered).
"""
from __future__ import annotations

from medradar.radar.fda_documents import find_sections

#: 正文必须**另起一行**。标题后面跟一个空格再接正文，是抽取器刻意不认的形态（与「表格两列」区分不开），
#: 第一版把 BODY 接在同一行，于是三条断言失败——**测试写了一个抽取器按设计拒绝的样本**。
BODY = "\nThe device is indicated for access to the vasculature and is 6 Fr in diameter."


def _names(text: str) -> list[str]:
    return [section["section_name"] for section in find_sections(text)]


def test_a_roman_numeral_prefix_is_stripped():
    assert "indications_for_use" in _names("II. INDICATIONS FOR USE" + BODY)


def test_a_multi_level_number_is_stripped():
    assert "device_description" in _names("4.2 Device Description" + BODY)


def test_an_upper_case_heading_at_the_end_of_a_line_is_found():
    assert "indications_for_use" in _names(
        "Expedited Access Pathway (EAP): No II. INDICATIONS FOR USE" + BODY)


def test_a_prose_mention_is_still_not_a_heading():
    """Mixed case and followed by more words - the narrow rule must refuse it."""
    prose = ("The report mentions indications for use in passing and then continues with other "
             "content that goes on and on without ever stopping here")
    assert _names(prose) == []


def test_a_short_upper_case_tail_is_not_treated_as_a_heading():
    """`STERILIZATION` is 13 chars; the tail rule requires ≥8, so `LIMITS` (6) must not fire."""
    assert _names("Field label: LIMITS\nThe device operates within stated limits and is 5 mm long.") == []
