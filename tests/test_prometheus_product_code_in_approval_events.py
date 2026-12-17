"""PROMETHEUS Round 4: approval events keep product_code; backfill repairs the 630 existing rows.

Measured 2026-12-17: 630 openfda_510k/openfda_pma events carried 0 product_code because
_events_from_510k/_events_from_pma dropped it; 364/535 research records therefore left the failures
section unknown. Local sources cover 491/535 subjects (510k_index 310, daily 19, pma_approval 171).
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

from medradar.intelligence.events.regulatory import _events_from_510k, _events_from_pma

ROOT = Path(__file__).resolve().parents[1]


def test_510k_and_pma_events_keep_product_code():
    k = _events_from_510k([{"k_number": "K260821", "applicant": "Anrei", "device_name": "IGNIS",
                           "decision_date": "2026-12-05", "product_code": "kge"}], window=60)
    assert k[0].extra["product_code"] == "KGE"
    p = _events_from_pma([{"pma_number": "P010031", "supplement_number": "S935", "applicant": "Medtronic",
                           "trade_name": "CONCERTO", "decision_date": "2026-11-20", "decision_code": "SESE",
                           "product_code": "NIK"}], window=60)
    assert p[0].extra["product_code"] == "NIK"


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "backfill_approval_product_codes", ROOT / "tools" / "ops" / "backfill_approval_product_codes.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_backfill_fills_510k_from_index_and_pma_from_reference(tmp_path):
    tool = _load_tool()
    radar = tmp_path / "radar.db"
    con = sqlite3.connect(radar)
    con.execute("CREATE TABLE intel_event(event_id TEXT, source_id TEXT, extra_json TEXT, updated_at TEXT)")
    con.execute("INSERT INTO intel_event VALUES(?,?,?,?)",
                ("e1", "openfda_510k", json.dumps({"k_number": "K260821", "device_name": "IGNIS"}), ""))
    con.execute("INSERT INTO intel_event VALUES(?,?,?,?)",
                ("e2", "openfda_pma", json.dumps({"pma_number": "P010031", "trade_name": "CONCERTO"}), ""))
    con.commit()
    con.close()
    index = tmp_path / "510k_index.json"
    index.write_text(json.dumps({"records": {"K260821": {"product_code": "KGE"}}}), encoding="utf-8")
    reference = tmp_path / "reference.db"
    ref = sqlite3.connect(reference)
    ref.execute("CREATE TABLE pma_approval(pma_number TEXT, product_code TEXT)")
    ref.execute("INSERT INTO pma_approval VALUES('P010031', 'NIK')")
    ref.commit()
    ref.close()
    (tmp_path / "daily").mkdir()
    stats = tool.backfill(str(radar), reference=str(reference), index=str(index),
                          daily_dir=str(tmp_path / "daily"), apply=True)
    assert stats["updated"] == 2, stats
    assert stats["from_index"] == 1 and stats["from_reference"] == 1, stats
    con = sqlite3.connect(radar)
    rows = dict(con.execute("SELECT event_id, extra_json FROM intel_event").fetchall())
    con.close()
    assert json.loads(rows["e1"])["product_code"] == "KGE"
    assert json.loads(rows["e2"])["product_code"] == "NIK"
