"""R106: 「we hold an official file」 is not 「we know nothing」 - 149 dossiers said the latter.

Measured 2026-12-12 on the 174 `监管依据 unknown`:

```
A 有文档但报 unknown（bug）  149
B 只有 pdf_link_check          0
C 什么都没有                  25
```

The 149 hold archived FDA documents - `letter`, `garbled_encoding`, `needs_ocr` - but the section only consulted
`pdf_link_check`, `fda_document_section` and `fda_letter_fact`. A document with no parseable sections fell through all
three and was reported `unknown`, which describes **our reader**, not the source.

After teaching the section what document it holds:

```
监管依据  present 228 -> 377 · unknown 174 -> 25
```

and the message names the limit instead of hiding it:

```
持有官方文件但不能读出段落（状态 letter）：可确认该编号有官方文件，技术内容不可读
```

**The ordering bug this round produced and its own test caught**: the generic 「held」 branch was written before the letter
branch, so a subject with a parsed letter fact got the vaguer message. The specific fact must win over the general one.
"""
from __future__ import annotations

import sqlite3

from medradar.radar.research import _regulatory_section


def _stores(tmp_path, *, state: str | None):
    reference = sqlite3.connect(tmp_path / "ref.db")
    reference.row_factory = sqlite3.Row
    reference.executescript(
        "CREATE TABLE fda_document (document_id INTEGER PRIMARY KEY, product_id TEXT, text_state TEXT,"
        " text_chars INTEGER);"
        "CREATE TABLE fda_letter_fact (product_id TEXT PRIMARY KEY, decision_date TEXT, trade_name TEXT,"
        " submission_no TEXT, chars INTEGER, source_url TEXT, extracted_at TEXT);")
    if state:
        reference.execute("INSERT INTO fda_document VALUES (1,'K253508',?,14379)", (state,))
    reference.commit()
    radar = sqlite3.connect(tmp_path / "radar.db")
    radar.row_factory = sqlite3.Row
    radar.executescript("CREATE TABLE spec_counts (identifier TEXT PRIMARY KEY, sections INTEGER, specs INTEGER,"
                        " rejected INTEGER, computed_at TEXT, file_mtime REAL);")
    radar.commit()
    return reference, radar


def test_a_held_but_unreadable_document_is_present_not_unknown(tmp_path):
    reference, radar = _stores(tmp_path, state="garbled_encoding")
    try:
        section = _regulatory_section(reference, radar, "K253508")
        assert section.status == "present"
        assert any("garbled_encoding" in fact for fact in section.facts), section.facts
        assert "技术内容不可读" in (section.gap or ""), section.gap
    finally:
        reference.close()
        radar.close()


def test_the_specific_letter_fact_beats_the_generic_held_message(tmp_path):
    """The ordering the first version got wrong: a parsed letter is more informative than 「a file we cannot read」."""
    reference, radar = _stores(tmp_path, state="letter")
    try:
        reference.execute("INSERT INTO fda_letter_fact VALUES"
                          " ('K253508','October 29, 2026','Vietglove C','K253508',14379,'u','t')")
        reference.commit()
        section = _regulatory_section(reference, radar, "K253508")
        assert "不是摘要" in (section.gap or ""), section.gap
        assert "不能读出段落" not in (section.gap or ""), section.gap
    finally:
        reference.close()
        radar.close()


def test_nothing_held_at_all_stays_unknown(tmp_path):
    reference, radar = _stores(tmp_path, state=None)
    try:
        section = _regulatory_section(reference, radar, "K999999")
        assert section.status == "unknown"
        assert "无法判断" in (section.gap or ""), section.gap
    finally:
        reference.close()
        radar.close()
