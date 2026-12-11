"""R105: the regulatory section was calling an official letter `unknown`.

Measured 2026-12-12, before and after wiring `fda_letter_fact` into `_regulatory_section`:

```
监管依据   before: present 175 · unknown 227
           after:  present 228 · unknown 174
53 个「只采到信」的主体：监管依据 present 53/53
```

The section used to consult only `pdf_link_check` and `fda_document_section`, so a subject whose only document is a decision
letter reported 「既没有 pdf_link_check 行，也没有已归档正文」 — while the library held the letter's full text and, since
R104, its decision date and trade name.

The new fact is quoted from the original document and says what it is:

```
FDA 函件原文：November 20, 2026 作出决定；器械「Ventway Sparrow (VWSP -100)…」
FDA 函件原文：November 12, 2026 作出决定；编号 K261816（函件 26,730 字，本库无摘要）
```

and the gap text states the limit instead of leaving it to the reader:

```
持有的是 FDA 决定函原文，不是摘要：可确认批准与商品名，无法技术阅读
```
"""
from __future__ import annotations

import sqlite3

from medradar.radar.research import _regulatory_section


def _stores(tmp_path):
    reference = sqlite3.connect(tmp_path / "ref.db")
    reference.row_factory = sqlite3.Row
    reference.executescript(
        "CREATE TABLE fda_document (document_id INTEGER PRIMARY KEY, product_id TEXT, text_state TEXT,"
        " text_chars INTEGER);"
        "CREATE TABLE fda_letter_fact (product_id TEXT PRIMARY KEY, decision_date TEXT, trade_name TEXT,"
        " submission_no TEXT, chars INTEGER, source_url TEXT, extracted_at TEXT);")
    reference.execute("INSERT INTO fda_document VALUES (1,'K253508','letter',14379)")
    reference.execute("INSERT INTO fda_letter_fact VALUES"
                      " ('K253508','October 29, 2026','Vietglove C','K253508',14379,'u','t')")
    reference.commit()
    radar = sqlite3.connect(tmp_path / "radar.db")
    radar.row_factory = sqlite3.Row
    radar.executescript("CREATE TABLE spec_counts (identifier TEXT PRIMARY KEY, sections INTEGER, specs INTEGER,"
                        " rejected INTEGER, computed_at TEXT, file_mtime REAL);")
    radar.commit()
    return reference, radar


def test_a_letter_makes_the_regulatory_section_present(tmp_path):
    reference, radar = _stores(tmp_path)
    try:
        section = _regulatory_section(reference, radar, "K253508")
        assert section.status == "present"
        assert any("October 29, 2026" in fact for fact in section.facts), section.facts
        assert any("Vietglove C" in fact for fact in section.facts), section.facts
    finally:
        reference.close()
        radar.close()


def test_the_gap_says_the_document_is_a_letter_not_a_summary(tmp_path):
    reference, radar = _stores(tmp_path)
    try:
        section = _regulatory_section(reference, radar, "K253508")
        assert "不是摘要" in (section.gap or ""), section.gap
        assert "无法技术阅读" in (section.gap or ""), section.gap
    finally:
        reference.close()
        radar.close()


def test_a_subject_with_nothing_still_reports_unknown(tmp_path):
    reference, radar = _stores(tmp_path)
    try:
        section = _regulatory_section(reference, radar, "K999999")
        assert section.status == "unknown"
        assert "无法判断" in (section.gap or ""), section.gap
    finally:
        reference.close()
        radar.close()


def test_the_fact_cites_the_table_it_came_from(tmp_path):
    reference, radar = _stores(tmp_path)
    try:
        section = _regulatory_section(reference, radar, "K253508")
        assert any(item.get("table") == "fda_letter_fact" for item in section.evidence), section.evidence
    finally:
        reference.close()
        radar.close()
