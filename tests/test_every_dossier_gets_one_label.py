"""R92: `absent` was a bucket holding two different facts - now each dossier gets one label.

Measured on production 2026-12-12 (`spec_section_census.py`):

```
技术参数 口径普查 · 402 份档案 · 已归档文档 290 份 · 有值主体 21,662
  族          RENDERED   STALE   NO_DOCUMENT   NO_VALUES   OTHER
  510(k)           132       0            52          60       0
  PMA               91       0            24          43       0
  合计             223       0            76         103       0
```

So of the 402 dossiers: **223 render** a value, **76 have no archived document at all** (a collection gap, and the next
round's work), **103 have a document whose sections genuinely carry no unit-bearing number** (the corpus's answer, not a
missing step), and **0 are stale** - no process backlog hides in the number.

The label order is the part that matters: `STALE` is checked **before** the document checks, because a dossier with values
that was never re-run is a process bug, and calling it 「no document」 would send the next round to the wrong place.
"""
from __future__ import annotations

from tools.ops.spec_section_census import (NO_DOCUMENT, NO_VALUES, OTHER, RENDERED, STALE,
                                           classify, family)


def test_a_rendered_section_is_rendered_whatever_else_is_true():
    assert classify(section_status="present", has_document=False, has_values=False) == RENDERED


def test_values_without_rendering_is_stale_not_a_gap():
    """Order matters: this is a process bug, and calling it `NO_DOCUMENT` would misdirect the next round."""
    assert classify(section_status="absent", has_document=True, has_values=True) == STALE
    assert classify(section_status=None, has_document=False, has_values=True) == STALE


def test_no_document_is_a_collection_gap():
    assert classify(section_status="absent", has_document=False, has_values=False) == NO_DOCUMENT
    assert classify(section_status="unknown", has_document=False, has_values=False) == NO_DOCUMENT


def test_a_document_without_values_is_the_corpus_answering():
    assert classify(section_status="absent", has_document=True, has_values=False) == NO_VALUES


def test_every_combination_maps_to_exactly_one_label():
    seen = set()
    for status in ("present", "absent", "unknown", None):
        for has_document in (True, False):
            for has_values in (True, False):
                seen.add(classify(section_status=status, has_document=has_document, has_values=has_values))
    assert seen == {RENDERED, STALE, NO_DOCUMENT, NO_VALUES, OTHER} - {OTHER}, seen


def test_the_family_split_separates_the_two_document_lanes():
    assert family("P010033") == "PMA"
    assert family("K263850") == "510(k)"
    assert family("") == "OTHER"
