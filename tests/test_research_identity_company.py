"""#577：企业跳转必须按 FDA 申请人匹配 company_id，不能只靠名称归一化。

用内存假库构造 pma_approval / company 两张表，直接调 _identity_section，
断言：申请人精确命中 company.name 时，facts 里带 company_id，evidence 指向 company 表。
"""

from __future__ import annotations

import sqlite3

from medradar.radar.research import PRESENT, _identity_section


def _store() -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(
        """
        CREATE TABLE pma_approval (
            pma_number TEXT, applicant TEXT, trade_name TEXT, generic_name TEXT,
            product_code TEXT, decision_date TEXT, device_class TEXT);
        CREATE TABLE company (company_id TEXT, name TEXT);
        """
    )
    connection.execute(
        "INSERT INTO pma_approval VALUES (?,?,?,?,?,?,?)",
        ("P130008", "MEDTRONIC MINIMED", "MiniMed 670G", "", "LZG", "2016-09-28", "3"),
    )
    connection.execute(
        "INSERT INTO company VALUES (?,?)", ("C0001", "MEDTRONIC MINIMED"))
    connection.commit()
    return connection


def test_identity_matches_company_by_fda_applicant():
    store = _store()
    try:
        section = _identity_section(store, "P130008")
    finally:
        store.close()

    assert section.status == PRESENT
    joined = " ".join(section.facts)
    assert "company_id C0001" in joined, joined
    assert any(item.get("table") == "company" and item.get("key") == "C0001"
               for item in section.evidence), section.evidence


def test_identity_says_no_company_page_when_applicant_unmatched():
    store = _store()
    try:
        store.execute("DELETE FROM company")
        store.commit()
        section = _identity_section(store, "P130008")
    finally:
        store.close()

    joined = " ".join(section.facts)
    assert "company 表未收录" in joined, joined
    assert not any(item.get("table") == "company" for item in section.evidence)
