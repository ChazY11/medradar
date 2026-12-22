"""PHASE II: daily brief MAUDE adverse-event lane (my-radar 不良事件信号 filter was always 0)."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import daily_collect as dc  # noqa: E402


def test_maude_lane_groups_recent_reports_and_flags_adverse_event(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.executescript("""
        CREATE TABLE observation (observation_id TEXT, source TEXT, latest_version_id INTEGER);
        CREATE TABLE observation_version (version_id INTEGER, payload TEXT);
    """)
    rows = [
        {"manufacturer": "Acme", "brand_name": "Monitor X", "event_type": "Malfunction",
         "product_problems": ["Alarm"], "date_received": "20261130", "mdr_report_key": "1"},
        {"manufacturer": "Acme", "brand_name": "Monitor X", "event_type": "Injury",
         "product_problems": ["Alarm"], "date_received": "20261128", "mdr_report_key": "2"},
        {"manufacturer": "Other", "brand_name": "Pump", "event_type": "Malfunction",
         "product_problems": ["Flow"], "date_received": "20261129", "mdr_report_key": "3"},
        {"manufacturer": "Old", "brand_name": "Old", "event_type": "Malfunction",
         "product_problems": [], "date_received": "20250101", "mdr_report_key": "4"},
    ]
    for i, row in enumerate(rows, 1):
        con.execute("INSERT INTO observation VALUES (?, 'openfda_maude', ?)", (f"mdr:{i}", i))
        con.execute("INSERT INTO observation_version VALUES (?, ?)", (i, json.dumps(row)))
    con.commit()
    con.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = dc.source_openfda_maude("2026-12-22", "2026-12-22")
    assert len(items) == 2
    top = items[0]
    assert top["kind"] == "adverse_event"
    assert "Acme" in top["title"] and "2 例" in top["title"]
    assert "mdrfoi__id=1" in top["url"]
    assert top["published_raw"] == "2026-11-30"
    assert "2026-11-30" in top["summary"]
    assert items[1]["company"] == "Other"


def test_maude_lane_is_registered_and_labelled():
    assert dc.SOURCES.get("maude") is dc.source_openfda_maude
    assert dc.DATE_AWARE.get("maude") is True
    assert dc.KIND_LABEL["adverse_event"] == "不良事件"
    assert "adverse_event" in dc.KIND_ORDER
    from medradar.radar import daily
    assert daily.KIND_LABEL["adverse_event"] == "不良事件"
    assert daily.SOURCE_LABEL.get("maude")


def test_myradar_classifies_maude_item_as_adverse_event_signal(tmp_path, monkeypatch):
    try:
        from medradar.myradar.catalogs import Catalogs
        from medradar.myradar.engine import classify_event
    except Exception:
        return  # offline suite without optional deps
    ev = {"title": "MAUDE 不良事件：Acme — Monitor X 报告 2 例（Malfunction 1、Injury 1）",
          "summary": "FDA MAUDE 收到 2 份报告", "source": "FDA MAUDE 不良事件",
          "url": "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfMAUDE/search.cfm",
          "kind": "adverse_event"}
    out = classify_event(ev, Catalogs())
    assert "adverse_event_signal" in (out.get("event_type_ids") or [])
