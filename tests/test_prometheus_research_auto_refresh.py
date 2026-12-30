"""PROMETHEUS Round 12: research-refresh rotates oldest-first and the research timer runs it."""
from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.research import refresh_reports

ROOT = Path(__file__).resolve().parents[1]


def _fixtures(tmp_path):
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE research_report (report_id TEXT PRIMARY KEY, task_id TEXT, kind TEXT, subject TEXT,"
                " title TEXT, generated_at TEXT, sections TEXT, facts_count INTEGER, gaps_count INTEGER, evidence_count INTEGER)")
    con.execute("INSERT INTO research_report VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("device:K260821:old", None, "device", "K260821", "old", "2026-12-01T00:00:00+00:00", "[]", 0, 0, 0))
    con.execute("INSERT INTO research_report VALUES(?,?,?,?,?,?,?,?,?,?)",
                ("device:K260822:new", None, "device", "K260822", "new", "2026-12-10T00:00:00+00:00", "[]", 0, 0, 0))
    con.commit()
    con.close()
    reference = tmp_path / "reference.db"
    ref = sqlite3.connect(reference)
    ref.executescript("""
      CREATE TABLE pma_approval(pma_number TEXT, supplement_number TEXT DEFAULT '', applicant TEXT,
        trade_name TEXT, generic_name TEXT, product_code TEXT, decision_date TEXT, device_class TEXT);
      CREATE TABLE product_name(k_number TEXT PRIMARY KEY, name TEXT, section TEXT, evidence TEXT, extracted_at TEXT);
      CREATE TABLE maude_failure_index(product_code TEXT, model_norm TEXT, brand_norm TEXT, event_type TEXT, date_received TEXT);
    """)
    ref.commit()
    ref.close()
    return radar, reference


def test_refresh_oldest_first_regenerates_the_oldest_subject(tmp_path, monkeypatch):
    radar, reference = _fixtures(tmp_path)
    monkeypatch.setenv("MEDRADAR_CORPUS_DIR", str(tmp_path / "corpus"))
    result = refresh_reports(radar, reference, limit=1, oldest_first=True)
    assert result["regenerated"] == 1, result
    assert result["items"][0]["subject"] == "K260821"
    latest = refresh_reports(radar, reference, limit=1, oldest_first=False)
    assert latest["items"][0]["subject"] in {"K260821", "K260822"}


def test_research_service_rotates_oldest_reports_after_each_pass():
    unit = (ROOT / "deploy" / "systemd" / "medradar-research.service").read_text(encoding="utf-8")
    post = next(line for line in unit.splitlines() if line.startswith("ExecStartPost="))
    assert "research-refresh --limit 25 --oldest" in post
    assert not post.startswith("ExecStartPost=-"), "refresh failures must fail the unit instead of being ignored"
