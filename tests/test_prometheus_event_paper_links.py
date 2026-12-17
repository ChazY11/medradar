"""PROMETHEUS Round 36: any evidence source_url (including PubMed paper links) renders on event detail."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research_pages import detail_body

SUBJECT = "ev_0123456789abcdef01234567"


def _db(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE research_report (report_id TEXT, task_id TEXT, kind TEXT, subject TEXT, title TEXT,"
                " generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    sections = [{"id": "papers", "title": "论文", "status": "present",
                 "facts": ["论文关联 1 条（人工判据，title 级）"],
                 "evidence": [{"table": "paper_device_link", "key": "12345678",
                               "source_url": "https://pubmed.ncbi.nlm.nih.gov/12345678/",
                               "source": "PubMed"}]}]
    con.execute("INSERT INTO research_report VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("r1", None, "event", SUBJECT, "event title", "2026-12-17T00:00:00+00:00",
                 json.dumps(sections), 1, 0, 1))
    con.commit()
    con.close()
    return path


def test_event_detail_renders_pubmed_source_link(tmp_path):
    db = _db(tmp_path)
    html = detail_body(db, SUBJECT)
    assert html is not None
    assert '<a href="https://pubmed.ncbi.nlm.nih.gov/12345678/" rel="noopener">原文链接</a>' in html
