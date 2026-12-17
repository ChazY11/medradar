"""PROMETHEUS Round 26: patents assignee lookup matches normalized company names."""
from __future__ import annotations

import sqlite3

from medradar.radar.research import ABSENT, PRESENT, _company_name_core, _patents_section


def _store():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE bulk_patent_assignee (patent_id TEXT, organization TEXT, organization_norm TEXT)")
    con.executemany("INSERT INTO bulk_patent_assignee VALUES (?,?,?)", [
        ("p1", "DEPUY SPINE, INC.", "DEPUY SPINE"),
        ("p1", "Depuy Spine, Inc", "DEPUY SPINE"),
        ("p2", "Depuy Synthes", "DEPUY SYNTHES"),
        ("p3", "MEDTRONIC", "MEDTRONIC"),
    ])
    con.commit()
    return con


def test_patents_assignee_lookup_normalizes_legal_suffixes_and_subcompanies():
    con = _store()
    assert _company_name_core("Depuy, Inc.") == "DEPUY"
    section = _patents_section(con, "Depuy, Inc.")
    assert section.status == PRESENT
    facts = " ".join(section.facts)
    assert "2 件" in facts
    assert "归一化匹配" in facts
    con.close()


def test_patents_assignee_lookup_still_absent_for_uncovered_company():
    con = _store()
    section = _patents_section(con, "Nonexistent Medical, Inc.")
    assert section.status == ABSENT
    con.close()
