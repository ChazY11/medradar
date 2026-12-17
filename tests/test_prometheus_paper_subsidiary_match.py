"""PROMETHEUS Round 49: paper matching also handles subsidiary/longer company names (e.g. Boston Scientific Limited)."""
from __future__ import annotations

import sqlite3

from medradar.radar.research import ABSENT, PRESENT, _papers_section


def _store():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE paper_device_link (brand TEXT, company TEXT, pmid TEXT, title TEXT, year TEXT, match_level TEXT)")
    con.execute("INSERT INTO paper_device_link VALUES (?,?,?,?,?,?)",
                ("WaveWriter", "Boston Scientific", "12345678", "Spinal cord stimulation study", "2024", "brand"))
    return con


def test_papers_match_longer_subsidiary_company_name():
    con = _store()
    section = _papers_section(con, None, "Boston Scientific Limited")
    assert section.status == PRESENT
    facts = " ".join(section.facts)
    assert "论文关联 1 条" in facts
    assert "归一化匹配" in facts and "公司级" in facts
    con.close()


def test_papers_still_absent_for_unrelated_company():
    con = _store()
    assert _papers_section(con, None, "Teleflex Medical").status == ABSENT
    con.close()
