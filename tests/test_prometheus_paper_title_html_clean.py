"""PROMETHEUS Round 89: paper titles decode HTML entities and strip markup."""
from __future__ import annotations

import sqlite3

from medradar.radar.research import PRESENT, _clean_paper_title, _papers_section


def test_paper_title_html_entities_and_tags_stripped(tmp_path):
    db = tmp_path / "ref.db"
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE paper_device_link (brand TEXT, company TEXT, paper_id TEXT, pmid TEXT,"
                " title TEXT, year TEXT, match_level TEXT, source TEXT, query TEXT, fetched_at TEXT)")
    con.execute("INSERT INTO paper_device_link VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("MICRA", "Medtronic", "p1", "12345",
                 "&lt;i&gt;In vivo&lt;/i&gt; study &amp; &lt;sup&gt;2&lt;/sup&gt; results", "2026", "brand", "pubmed", "q", "2026"))
    con.commit()
    section = _papers_section(con, "MICRA", "Medtronic")
    con.close()
    assert section.status == PRESENT
    text = " ".join(section.facts)
    assert "In vivo study & 2 results" in text
    assert "&lt;" not in text and "<i>" not in text and "<sup>" not in text
    assert section.evidence[1]["title"] == "In vivo study & 2 results"
    assert _clean_paper_title("A &amp;amp; B &lt;b&gt;bold&lt;/b&gt;") == "A & B bold"
