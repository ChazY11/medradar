"""R97: the uncovered part of the corpus, and the 95 documents that carry no section at all.

Measured on production 2026-12-12:

```
段落覆盖率 · 380 份文档 · 正文 18,486,091 字 · 进段落 12,127,370 字 · 覆盖 66%
0 节文档：95 份（正文合计 3,114,773 字）· 其中 83 份档案仍是 absent/unknown
P220013 (pma_ssed)   15,766 chars · 0 节 · 标题行 'Dear Bridget Neumann:'
K253508 (510k_summary) 14,379 chars · 0 节 · 标题行 'Dear Harry Vuong:'
```

The two opened documents are **letters**, not summaries - so `find_sections` returning nothing is correct, and the real
defect is **document-type selection at fetch time**, not heading detection. The coverage arithmetic below is what made the
95 visible; before it they counted as 「documents we have」.
"""
from __future__ import annotations

from tools.ops.section_coverage import uncovered_of


def test_a_document_with_no_sections_is_entirely_uncovered():
    assert uncovered_of({"text_chars": 1000, "spans": []}) == 1000


def test_overlapping_spans_are_not_double_counted():
    """The same heading can appear twice; naive summing would report coverage above 100%."""
    assert uncovered_of({"text_chars": 1000, "spans": [(0, 400), (200, 600)]}) == 400


def test_spans_outside_the_text_are_clipped():
    assert uncovered_of({"text_chars": 500, "spans": [(0, 900)]}) == 0


def test_partial_coverage_is_the_remainder():
    assert uncovered_of({"text_chars": 1000, "spans": [(100, 300), (500, 800)]}) == 500


def test_an_empty_document_has_no_uncovered_text():
    assert uncovered_of({"text_chars": 0, "spans": []}) == 0
