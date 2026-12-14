"""Existing source fields must survive research-record generation and reach the evidence reader."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import _events_section, _papers_section, _regulatory_section
from medradar.radar.research_experience import render_report


def _connection(schema: str) -> sqlite3.Connection:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.executescript(schema)
    return connection


def _render(section) -> str:
    return render_report({"subject": "K123456", "title": "Evidence fixture",
                          "facts_count": len(section.facts), "gaps_count": 0,
                          "evidence_count": len(section.evidence), "sections": [section.as_dict()]})


def test_regulatory_evidence_preserves_the_checked_fda_url_and_measurement_metadata():
    store = _connection("""
        CREATE TABLE pdf_link_check(k_number TEXT, url TEXT, http_status INTEGER,
            content_bytes INTEGER, checked_at TEXT, note TEXT);
    """)
    store.execute("INSERT INTO pdf_link_check VALUES (?,?,?,?,?,?)",
                  ("K123456", "https://www.accessdata.fda.gov/cdrh_docs/pdf/K123456.pdf",
                   200, 1264000, "2026-12-14T00:00:00Z", "ok"))
    section = _regulatory_section(store, _connection(""), "K123456")
    item = next(item for item in section.evidence if item["table"] == "pdf_link_check")
    assert item["source_url"] == "https://www.accessdata.fda.gov/cdrh_docs/pdf/K123456.pdf"
    assert item["http_status"] == 200
    assert item["content_bytes"] == 1264000
    assert item["checked_at"] == "2026-12-14T00:00:00Z"
    body = _render(section)
    assert '<a class="research-source-link"' in body
    assert 'href="https://www.accessdata.fda.gov/cdrh_docs/pdf/K123456.pdf"' in body
    assert "HTTP 200" in body and "1,264,000" in body


def test_paper_evidence_keeps_pmid_and_only_numeric_pmids_become_pubmed_links():
    store = _connection("""
        CREATE TABLE paper_device_link(brand TEXT, company TEXT, pmid TEXT,
            title TEXT, year TEXT, match_level TEXT);
    """)
    store.executemany("INSERT INTO paper_device_link VALUES (?,?,?,?,?,?)", [
        ("TheraSphere", None, "12345678", "Dosimetry of TheraSphere", "2026", "title"),
        ("TheraSphere", None, "not-a-pmid", "Invalid identifier control", "2025", "title"),
    ])
    section = _papers_section(store, "TheraSphere", None)
    assert len(section.evidence) == 3  # one aggregate plus two actual work references
    valid = next(item for item in section.evidence if item.get("pmid") == "12345678")
    invalid = next(item for item in section.evidence if item.get("pmid") == "not-a-pmid")
    assert valid["source_url"] == "https://pubmed.ncbi.nlm.nih.gov/12345678/"
    assert valid["title"] == "Dosimetry of TheraSphere"
    assert valid["year"] == "2026" and valid["match_level"] == "title"
    assert "source_url" not in invalid
    body = _render(section)
    assert body.count("https://pubmed.ncbi.nlm.nih.gov/12345678/") == 1
    assert "not-a-pmid" in body
    assert 'href="https://pubmed.ncbi.nlm.nih.gov/not-a-pmid/"' not in body


def test_event_evidence_uses_the_original_url_and_tolerates_bad_legacy_payloads():
    radar = _connection("""
        CREATE TABLE intel_event(event_id TEXT, event_type TEXT, event_date TEXT,
            title TEXT, source_id TEXT, evidence_json TEXT);
    """)
    radar.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?)", [
        ("evt-good", "regulatory_approval", "2026-12-14", "FDA clears K123456", "openfda_510k",
         json.dumps([{"url": "https://www.fda.gov/example"}])),
        ("evt-bad-json", "regulatory_approval", "2026-12-13", "Older K123456 record", "legacy", "{broken"),
        ("evt-unsafe", "regulatory_approval", "2026-12-12", "Unsafe K123456 record", "legacy",
         json.dumps([{"url": "javascript:alert(1)"}])) ,
    ])
    section = _events_section(radar, "K123456")
    assert len(section.evidence) == 4  # aggregate plus three event records
    good = next(item for item in section.evidence if item.get("key") == "evt-good")
    assert good["source_url"] == "https://www.fda.gov/example"
    assert good["title"] == "FDA clears K123456" and good["source"] == "openfda_510k"
    bad = next(item for item in section.evidence if item.get("key") == "evt-bad-json")
    assert "source_url" not in bad
    body = _render(section)
    assert 'href="https://www.fda.gov/example"' in body
    assert 'href="javascript:' not in body
    assert "Unsafe K123456 record" in body
