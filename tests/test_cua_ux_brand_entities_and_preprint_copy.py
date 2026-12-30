"""Round 230: real-Chrome CUA findings, locked as regressions.

R229-UX-1: /answer device examples printed stored HTML entities literally (&#8482;, &#174;, &trade;).
R229-UX-2: /preprints Chinese copy exposed internal jargon "round 148".
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_answer_device_titles_decode_stored_html_entities_for_display():
    from medradar.radar.answer import search

    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE udi_company (company_name TEXT, device_count INTEGER);
        CREATE TABLE udi_device (di TEXT, brand_name TEXT, company_name TEXT, version_or_model TEXT, labeler_duns TEXT);
        CREATE TABLE udi_premarket (submission_number TEXT);
    """)
    con.execute("INSERT INTO udi_company VALUES ('BD Biosciences', 4)")
    con.executemany("INSERT INTO udi_device VALUES (?,?,?,?,?)", [
        ("DI1", "BD FACSCanto&#8482;", "BD Biosciences", "FC1", "D1"),
        ("DI2", "BD Vacutainer&#174; tube", "BD Biosciences", "VT1", "D2"),
        ("DI3", "Cocktail &trade; analyzer", "BD Biosciences", "CT1", "D3"),
    ])
    con.commit()
    result = search(SimpleNamespace(conn=con), "BD")
    dev = next(lane for lane in result["lanes"] if lane["key"] == "devices")
    titles = " | ".join(str(row["title"]) for row in dev["rows"])
    assert "BD FACSCanto™" in titles and "BD Vacutainer® tube" in titles
    for literal in ("&#8482;", "&#174;", "&trade;"):
        assert literal not in titles, (literal, titles)


def test_preprints_explanation_uses_reader_copy_not_internal_round_jargon(tmp_path, monkeypatch):
    from medradar.radar.pages import _bodyless_page

    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    cache = {"a_fresh": {"identifier": "a_fresh", "abstract": "Background: real findings.",
                         "fetched_at_epoch": time.time()}}
    (tmp_path / "paper_abstracts.json").write_text(json.dumps(cache), encoding="utf-8")
    rows = [
        {"identifier": "a_fresh", "title": "Fresh abstract", "status": "failed", "published": "2026-11-30"},
        {"identifier": "PMC13678495", "title": "Unseen record", "status": "failed", "published": "2026-12-01"},
    ]
    payload = {"available": True, "total": 2, "by_status": {"failed": 2},
               "rows": rows, "corpus": str(tmp_path), "shown": 2, "scanned": 3}
    html = _bodyless_page(payload, all_rows=rows)
    assert "round 148" not in html
    assert "较新的记录带有标题与日期，更早的只有标识符" in html
