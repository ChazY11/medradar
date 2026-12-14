"""Archived FDA sections should be readable evidence, not only a row count."""
from __future__ import annotations

import sqlite3

from medradar.radar.research import _regulatory_section
from medradar.radar.research_experience import render_report


SCHEMA = """
CREATE TABLE fda_document(document_id INTEGER PRIMARY KEY, product_id TEXT,
    submission_kind TEXT, source_url TEXT, title TEXT, text_state TEXT, text_chars INTEGER);
CREATE TABLE fda_document_section(section_id INTEGER PRIMARY KEY, document_id INTEGER,
    section_name TEXT, heading_text TEXT, char_start INTEGER, char_end INTEGER,
    snippet TEXT, body TEXT);
"""


def _store(source_url: str = "https://www.accessdata.fda.gov/cdrh_docs/pdf/K123456.pdf"):
    store = sqlite3.connect(":memory:")
    store.row_factory = sqlite3.Row
    store.executescript(SCHEMA)
    store.execute("INSERT INTO fda_document VALUES (41,'K123456','510k_summary',?,?,'extracted',1000)",
                  (source_url, "K123456 FDA Summary"))
    store.executemany("INSERT INTO fda_document_section VALUES (?,?,?,?,?,?,?,?)", [
        (1, 41, "performance_testing", "Performance Testing", 900, 1100,
         "The device met the accuracy requirement.", "full body must not be queried"),
        (2, 41, "device_description", "Device Description", 100, 400,
         "The monitor has a 12-inch display.", None),
        (3, 41, "other_section", "Other", 500, 700, "A lower-priority section.", None),
        (4, 41, "principles_of_operation", "Principles of Operation", 600, 800,
         "The sensor measures oxygen saturation.", None),
    ])
    return store


def _render(section) -> str:
    return render_report({"subject": "K123456", "title": "Archived evidence",
                          "facts_count": len(section.facts), "gaps_count": 0,
                          "evidence_count": len(section.evidence), "sections": [section.as_dict()]})


def test_archived_sections_keep_engineering_order_snippets_locations_and_original_link():
    store = _store()
    queries = []
    store.set_trace_callback(queries.append)
    section = _regulatory_section(store, _store().execute("SELECT 1").connection, "K123456")
    aggregate = next(item for item in section.evidence if item.get("rows") == 4)
    assert aggregate["table"] == "fda_document_section"
    excerpts = [item for item in section.evidence if "section_name" in item]
    assert len(excerpts) == 3
    assert [item["section_name"] for item in excerpts] == [
        "device_description", "principles_of_operation", "performance_testing"]
    first = excerpts[0]
    assert first["document_id"] == 41
    assert first["heading_text"] == "Device Description"
    assert first["char_start"] == 100 and first["char_end"] == 400
    assert first["snippet"] == "The monitor has a 12-inch display."
    assert first["source_url"] == "https://www.accessdata.fda.gov/cdrh_docs/pdf/K123456.pdf"
    assert all("s.body" not in query and " body\n" not in query for query in queries)
    body = _render(section)
    assert "The monitor has a 12-inch display." in body
    assert "100–400" in body
    assert 'href="https://www.accessdata.fda.gov/cdrh_docs/pdf/K123456.pdf"' in body
    assert "Performance Testing" in body


def test_non_fda_and_empty_snippets_never_become_fake_source_links_or_quotes():
    store = _store("https://evil.example/K123456.pdf")
    store.execute("UPDATE fda_document_section SET snippet='' WHERE section_id=1")
    section = _regulatory_section(store, _store().execute("SELECT 1").connection, "K123456")
    body = _render(section)
    assert 'href="https://evil.example/K123456.pdf"' not in body
    assert "原件地址未通过 FDA 主机核验" in body
    assert "The monitor has a 12-inch display." in body
    performance = next(item for item in section.evidence if item.get("section_name") == "performance_testing")
    assert performance["snippet"] == ""
    assert performance["char_start"] == 900
