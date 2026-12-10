"""Round 726 (R8): a research record that only exists in a table has not been delivered.

Measured before this: `research_report` held 5 rows on production and `/research` answered 404. The work was real;
the delivery was not.

These tests pin the three things a reader depends on:

* the index says which table it looked in when it is empty (a blank page reads like a broken feature);
* each section prints its status **before** its facts, so "we could not measure this" cannot be skimmed as a fact;
* every evidence row names the table it came from, because "有证据" without a table is a claim.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from medradar.radar.research import ABSENT, PRESENT, UNKNOWN, ensure_research_tables, Section, save_report
from medradar.radar.research import ResearchRecord
from medradar.radar.research_pages import detail_body, index_body, report, reports


def _ledger(tmp_path: Path) -> Path:
    path = tmp_path / "radar.db"
    ensure_research_tables(path)
    return path


def _record(subject: str = "K263827") -> ResearchRecord:
    return ResearchRecord(subject=subject, title=f"{subject} 研究记录", sections=[
        Section("identity", "身份", PRESENT, ["PHILIPS · INTELLIVUE MX800"],
                [{"table": "product_name", "key": subject}]),
        Section("regulatory_basis", "监管依据", UNKNOWN, [],
                [], gap="既没有 pdf_link_check 行，也没有已归档正文"),
        Section("papers", "论文", ABSENT, [], [],
                gap="人工关联表里没有该品牌"),
    ])


def test_an_empty_store_says_which_table_it_looked_in(tmp_path):
    ledger = _ledger(tmp_path)
    body = index_body(ledger)
    assert "研究记录" in body
    assert "research_report" in body, "an empty page must name the table, not just be blank"
    assert reports(ledger) == []


def test_the_index_lists_one_row_per_subject_with_its_three_counts(tmp_path):
    ledger = _ledger(tmp_path)
    save_report(ledger, _record("K263827"), kind="device", generated_at="2026-12-11T00:00:00+00:00")
    save_report(ledger, _record("P010031"), kind="device", generated_at="2026-12-11T00:05:00+00:00")
    rows = reports(ledger)
    assert {row["subject"] for row in rows} == {"K263827", "P010031"}
    body = index_body(ledger)
    assert 'href="/research/K263827"' in body and 'href="/research/P010031"' in body


def test_each_section_prints_its_status_before_its_facts(tmp_path):
    ledger = _ledger(tmp_path)
    save_report(ledger, _record(), kind="device", generated_at="2026-12-11T00:00:00+00:00")
    body = detail_body(ledger, "K263827")
    assert body is not None
    identity = body.index("身份")
    assert "有证据" in body[identity:identity + 200]
    basis = body.index("监管依据")
    assert "查不了" in body[basis:basis + 200]
    assert "既没有 pdf_link_check 行" in body, "the reason must survive to the page, not only the database"
    papers = body.index("论文")
    assert "查过没有" in body[papers:papers + 200]


def test_every_evidence_row_names_its_table(tmp_path):
    ledger = _ledger(tmp_path)
    save_report(ledger, _record(), kind="device", generated_at="2026-12-11T00:00:00+00:00")
    body = detail_body(ledger, "K263827")
    assert "<code>product_name</code>" in body


def test_an_unknown_subject_has_no_body_so_the_route_can_answer_404(tmp_path):
    ledger = _ledger(tmp_path)
    assert detail_body(ledger, "K999999") is None
    assert report(ledger, "K999999") is None


def test_a_database_without_the_table_is_not_an_error_but_an_empty_list(tmp_path):
    """A fresh deployment has no research table yet; the page must not raise a 500 over that."""
    path = tmp_path / "bare.db"
    sqlite3.connect(str(path)).close()
    assert reports(path) == []
    assert "research_report" in index_body(path)


def test_sections_survive_the_round_trip_as_structured_data(tmp_path):
    ledger = _ledger(tmp_path)
    save_report(ledger, _record(), kind="device", generated_at="2026-12-11T00:00:00+00:00")
    connection = sqlite3.connect(str(ledger))
    try:
        raw = connection.execute("SELECT sections FROM research_report").fetchone()[0]
    finally:
        connection.close()
    sections = json.loads(raw)
    assert [section["status"] for section in sections] == [PRESENT, UNKNOWN, ABSENT]
    assert sections[0]["evidence"][0]["table"] == "product_name"
