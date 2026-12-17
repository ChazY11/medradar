"""PROMETHEUS Round 27: paper lookup matches normalized company names."""
from __future__ import annotations

import sqlite3

from medradar.radar.research import ABSENT, PRESENT, _papers_section


def _store():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE paper_device_link (brand TEXT, company TEXT, pmid TEXT, title TEXT, year TEXT, match_level TEXT)")
    con.executemany("INSERT INTO paper_device_link VALUES (?,?,?,?,?,?)", [
        ("MICRA", "Medtronic", "12345678", "Micra leadless pacing study", "2024", "brand"),
        ("WATCHMAN", "Boston Scientific", "23456789", "Watchman LAAC study", "2023", "brand"),
    ])
    con.commit()
    return con


def test_papers_lookup_normalizes_company_name_and_notes_the_match():
    con = _store()
    section = _papers_section(con, None, "Medtronic, Inc.")
    assert section.status == PRESENT
    facts = " ".join(section.facts)
    assert "论文关联 1 条" in facts
    assert "归一化匹配" in facts
    assert section.evidence[1]["source_url"] == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    con.close()


def test_papers_lookup_keeps_brand_and_absent_paths():
    con = _store()
    brand_section = _papers_section(con, "WATCHMAN", None)
    assert brand_section.status == PRESENT
    assert _papers_section(con, None, "Acme Medical, Inc.").status == ABSENT
    con.close()
