"""PROMETHEUS Round 22: device research event facts carry event ids and detail links them to /intel."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.research import _events_section
from medradar.radar.research_experience import _linkify

EVENT_ID = "ev_0123456789abcdef01234567"


def test_device_events_section_includes_event_ids_and_linkify_links_them():
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, event_date TEXT, title TEXT,"
                " source_id TEXT, evidence_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?)",
                (EVENT_ID, "regulatory_approval", "2026-12-05",
                 "Acme Medical 获 510(k) 清关 K260821：Device X", "openfda_510k", json.dumps([])))
    con.commit()
    section = _events_section(con, "K260821")
    assert any(EVENT_ID in fact for fact in section.facts)
    html = _linkify(" ".join(section.facts))
    assert f'<a class="research-inline-source" href="/intel/{EVENT_ID}">{EVENT_ID}</a>' in html
    con.close()
