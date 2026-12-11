"""R103: a stricter measure must not read as a regression.

R102 split the sectionless documents into `letter` (53) and `garbled_encoding` (5). The census still counted
`text_state='extracted'` as the only 「document we hold」, so `NO_DOCUMENT` jumped 26 -> 76 overnight - **the same corpus,
a narrower definition of "we have a document"**, reported as if we had lost 50 documents.

So the label set grows by two, and each names a different next step:

```
NO_DOCUMENT      一份都没采到        -> 采集任务
LETTER_ONLY      只采到信            -> 发布事实，不是缺口
UNREADABLE_DOC   文档读不出结构      -> 字形映射或 OCR
NO_VALUES        文档在、零值        -> 语料回答
```

Measured after the change on production:

```
族            RENDERED  STALE  NO_DOCUMENT  LETTER_ONLY  UNREADABLE_DOC  NO_VALUES
510(k)            156      0            0           46               0         42
PMA                97      0           24            0               5         32
合计              253      0           24           46               5         74
```

`NO_DOCUMENT` is back to **24** and every one of them is a PMA with nothing archived; the 46 letters and 5 unreadable files
are named as what they are.
"""
from __future__ import annotations

from tools.ops.spec_section_census import (LETTER_ONLY, NO_DOCUMENT, NO_VALUES, RENDERED, STALE,
                                           UNREADABLE_DOC, classify)


def test_a_letter_is_not_a_missing_document():
    assert classify(section_status="absent", has_document=True, has_values=False,
                    document_state="letter") == LETTER_ONLY


def test_an_unreadable_file_is_not_a_missing_document():
    for state in ("garbled_encoding", "needs_ocr", "needs_extractor"):
        assert classify(section_status="absent", has_document=True, has_values=False,
                        document_state=state) == UNREADABLE_DOC, state


def test_nothing_archived_stays_no_document():
    assert classify(section_status="absent", has_document=False, has_values=False) == NO_DOCUMENT
    assert classify(section_status="unknown", has_document=False, has_values=False) == NO_DOCUMENT


def test_a_readable_document_without_values_is_the_corpus_answering():
    assert classify(section_status="absent", has_document=True, has_values=False,
                    document_state="extracted") == NO_VALUES


def test_stale_and_rendered_keep_precedence():
    """A dossier holding values it never rendered is a process bug, whatever the document state says."""
    assert classify(section_status="absent", has_document=True, has_values=True,
                    document_state="letter") == STALE
    assert classify(section_status="present", has_document=False, has_values=False) == RENDERED
