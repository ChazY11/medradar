"""PROMETHEUS Round 5: the FDA letter-fact branch returned section id "regulatory" instead of "regulatory_basis".

Measured on production 2026-12-17: 53 of 535 latest research records (all regenerated at 05:23 UTC) had
sections with id "regulatory", so consumers reading the documented nine ids saw regulatory_basis as null.
"""
from __future__ import annotations

import sqlite3

from medradar.radar.research import PRESENT, research_subject


def test_letter_fact_branch_keeps_the_documented_section_id(tmp_path):
    reference = tmp_path / "reference.db"
    con = sqlite3.connect(reference)
    con.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE fda_letter_fact(product_id TEXT, decision_date TEXT, trade_name TEXT,
        submission_no TEXT, chars INTEGER);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
    """)
    con.execute("INSERT INTO fda_letter_fact VALUES('K260821', '2026-12-05', 'IGNIS', 'K260821', 1200)")
    con.commit()
    con.close()
    radar = tmp_path / "radar.db"
    sqlite3.connect(radar).close()
    record = research_subject(radar, reference, "K260821")
    ids = [section.section_id for section in record.sections]
    assert ids == ["identity", "regulatory_basis", "specs", "lineage", "failures",
                   "patents", "papers", "events", "open_questions"]
    by_id = {section.section_id: section for section in record.sections}
    assert by_id["regulatory_basis"].status == PRESENT
