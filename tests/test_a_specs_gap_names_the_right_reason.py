"""Round 732: three different reasons a research record has no numeric specifications.

Measured on production 2026-12-11:

    spec_counts  51,572 rows · every identifier starts with K · 0 rows after a P
                 24,461 (47.4%) carry unit-bearing values · 231,515 values in total

The record used to print one sentence for all of them: "提取器还没有跑过它". For a PMA that was false twice
- the extractor has no PMA lane at all, and "还没有" promised it would eventually run. A gap sentence that
is wrong about why is worse than no sentence, because it sends the reader to wait for something that is not
coming.

These tests pin the three branches: PMA (no lane, with the measured coverage), K with no row (corpus does
not cover it), and K with a row whose text was read but yielded nothing.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.research import ABSENT, UNKNOWN, ensure_research_tables, research_subject
from medradar.radar.research import Section


def _radar(tmp_path: Path, spec_rows: list[tuple[str, int, int, int]]) -> Path:
    path = tmp_path / "radar.db"
    ensure_research_tables(path)
    connection = sqlite3.connect(str(path))
    connection.execute(
        "CREATE TABLE spec_counts(identifier TEXT PRIMARY KEY, sections INTEGER NOT NULL,"
        " specs INTEGER NOT NULL, rejected INTEGER NOT NULL, computed_at TEXT NOT NULL,"
        " file_mtime REAL NOT NULL DEFAULT 0)")
    for identifier, sections, specs, rejected in spec_rows:
        connection.execute("INSERT INTO spec_counts VALUES(?,?,?,?,?,0)",
                           (identifier, sections, specs, rejected, "2026-12-10T19:22:37Z"))
    connection.commit()
    connection.close()
    return path


def _reference(tmp_path: Path) -> Path:
    path = tmp_path / "reference.db"
    connection = sqlite3.connect(str(path))
    connection.executescript(
        """
        CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT,
            evidence TEXT, extracted_at TEXT);
        CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
            trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT,
            date_received TEXT, decision_code TEXT, supplement_type TEXT, supplement_reason TEXT,
            advisory_committee TEXT, city TEXT, state TEXT, device_class TEXT, regulation_number TEXT,
            source_url TEXT);
        """
    )
    connection.execute("INSERT INTO product_name VALUES('K231029','Test Device','device_description','x','y')")
    connection.commit()
    connection.close()
    return path


def _specs(radar: Path, reference: Path, subject: str) -> Section:
    record = research_subject(radar, reference, subject)
    return next(section for section in record.sections if section.section_id == "specs")


def test_a_pma_without_an_archived_ssed_says_the_lane_exists_and_the_document_does_not(tmp_path):
    """Round 734 built the PMA lane, so "no lane" is no longer an honest reason for a missing row.

    R85 changed the wording once more: with no `pdf_link_check` row the section cannot tell 「FDA 未公开」 from
    「尚未采集」, so it must state what it knows and refuse the cause. This test now pins that refusal.
    """
    radar = _radar(tmp_path, [("K231029", 5, 337, 7)])
    reference = _reference(tmp_path)
    specs = _specs(radar, reference, "P010031")
    assert specs.status == UNKNOWN
    assert "本库没有这份 PMA 的 SSED 正文" in specs.gap
    assert "不作判断" in specs.gap, specs.gap


def test_a_pma_with_a_row_reports_a_lower_bound_and_says_so(tmp_path):
    """Snippet sections are truncated at 1,200 characters, so the count is a floor, not a total."""
    radar = _radar(tmp_path, [("P120003", 1, 9, 0)])
    reference = _reference(tmp_path)
    specs = _specs(radar, reference, "P120003")
    assert specs.status == "present"
    assert "下界" in specs.facts[1]
    assert "1,200" in specs.facts[1]


def test_a_pma_whose_snippets_yielded_nothing_is_absent_not_unknown(tmp_path):
    radar = _radar(tmp_path, [("P200041", 4, 0, 0)])
    reference = _reference(tmp_path)
    specs = _specs(radar, reference, "P200041")
    assert specs.status == ABSENT
    assert "没有带单位的数值" in specs.gap


def test_a_k_number_outside_the_corpus_is_a_coverage_statement(tmp_path):
    radar = _radar(tmp_path, [("K231029", 5, 337, 7)])
    reference = _reference(tmp_path)
    specs = _specs(radar, reference, "K999999")
    assert specs.status == UNKNOWN
    assert "本语料没有覆盖这份摘要" in specs.gap
    assert "还没有跑过" not in specs.gap


def test_a_k_number_whose_text_was_read_but_yielded_nothing_is_absent(tmp_path):
    radar = _radar(tmp_path, [("K000003", 3, 0, 2)])
    reference = _reference(tmp_path)
    specs = _specs(radar, reference, "K000003")
    assert specs.status == ABSENT
    assert "分段 3 段" in specs.facts[0]


def test_a_k_number_with_values_reports_them(tmp_path):
    radar = _radar(tmp_path, [("K231029", 5, 337, 7)])
    reference = _reference(tmp_path)
    specs = _specs(radar, reference, "K231029")
    assert specs.status == "present"
    assert "337" in specs.facts[0]
    assert specs.evidence[0]["table"] == "spec_counts"


