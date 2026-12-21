"""PROMETHEUS Round 24: /intel/<ev_...> resolves intel_event ledger rows, not just curated events.json."""
from __future__ import annotations

import json
import sqlite3

from medradar.radar.intel import ledger_event, ledger_event_page

EVENT_ID = "ev_0123456789abcdef01234567"


def _ledger(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event (event_id TEXT, event_type TEXT, title TEXT, summary TEXT, event_date TEXT,"
                " first_detected_at TEXT, source_id TEXT, importance REAL, confidence REAL, entities_json TEXT,"
                " evidence_json TEXT, extra_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (EVENT_ID, "investment", "Acme Medical 获 NIH 资助", "MRI project", "2026-12-12",
                 "2026-12-12T00:00:00+00:00", "nih_reporter", 0.7, 0.8,
                 json.dumps([{"name": "Acme Medical", "role": "grantee"}]),
                 json.dumps([{"url": "https://reporter.nih.gov/project-details/1", "quote": "grant"}]),
                 json.dumps({"award_amount_usd": 1500000})))
    con.commit()
    con.close()
    return path


def test_ledger_event_reads_intel_event_and_renders_page(tmp_path):
    ledger = _ledger(tmp_path)
    row = ledger_event(ledger, EVENT_ID)
    assert row is not None and row["event_id"] == EVENT_ID
    html = ledger_event_page(row, research_href=f"/research/{EVENT_ID}",
                             layout=lambda title, body, active="": body)
    assert "Acme Medical 获 NIH 资助" in html
    assert "类别：投资" in html
    assert "投资（investment）" not in html
    assert '<a href="/research?kind=event&amp;type=investment">同类事件研究 →</a>' in html
    assert "Acme Medical" in html
    assert f'<a href="/research/{EVENT_ID}">查看研究记录 →</a>' in html
    assert '<a href="https://reporter.nih.gov/project-details/1" target="_blank" rel="noopener noreferrer">查看原文 ↗</a>' in html
    assert "奖励金额（美元）：1500000" in html
    assert "award_amount_usd=" not in html
    assert "NIH RePORTER" in html and "（获资助方）" in html
    assert "情报编号" not in html
    assert ledger_event(ledger, "ev_missing") is None
