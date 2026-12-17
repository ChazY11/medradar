from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_recall_under_test", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)


def _db(root: Path, payload: dict, *, source_url: str = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=100260"):
    conn = sqlite3.connect(root / "radar.db")
    conn.execute("CREATE TABLE observation (observation_id TEXT, source TEXT, official_identifier TEXT, source_url TEXT, published_at TEXT, first_observed_at TEXT, latest_version_id TEXT)")
    conn.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    conn.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?)",
                 ("o1", "openfda_recall", "Z-0611-2027", source_url, "2026-12-04",
                  "2026-12-12T00:58:14+00:00", "v1"))
    conn.execute("INSERT INTO observation_version VALUES (?,?)", ("v1", json.dumps(payload)))
    conn.commit()
    conn.close()


def test_recall_lane_uses_fda_posting_date_firm_date_and_product_detail_url(tmp_path: Path, monkeypatch):
    payload = {
        "event_date_posted": "2026-12-04", "event_date_initiated": "2026-11-03",
        "cfres_id": "223818", "res_event_number": "100260", "product_res_number": "Z-0611-2027",
        "recalling_firm": "Bolton Medical Inc.", "product_description": "Brand Name: TREO\nProduct Description: stent-graft",
        "reason_for_recall": "Due to elevated endotoxin levels on the delivery system", "product_code": "MIH",
    }
    _db(tmp_path, payload)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall("2026-12-13")
    assert len(items) == 1
    item = items[0]
    assert item["published_raw"] == "2026-12-04", item
    assert item["url"].endswith("id=223818"), item
    assert "id=100260" not in item["url"]
    assert "厂商发起：2026-11-03" in item["summary"]
    assert "TREO" in item["title"]


def test_recall_lane_falls_back_to_stored_url_when_cfres_id_is_missing(tmp_path: Path, monkeypatch):
    payload = {"event_date_posted": "2026-12-04", "recalling_firm": "Firm", "product_description": "Device"}
    _db(tmp_path, payload, source_url="https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=100260")
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    item = daily.source_openfda_recall("2026-12-13")[0]
    assert item["url"] == "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id=100260"


def test_recall_lane_does_not_leak_later_observations_into_a_backfilled_day(tmp_path: Path, monkeypatch):
    payload = {"event_date_posted": "2026-12-04", "recalling_firm": "Bolton Medical Inc.",
               "product_description": "Brand Name: TREO\nProduct Description: stent-graft"}
    _db(tmp_path, payload)
    conn = sqlite3.connect(tmp_path / "radar.db")
    later = {"event_date_posted": "2026-12-14", "recalling_firm": "Another Firm",
             "product_description": "Other device"}
    conn.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?)",
                 ("o2", "openfda_recall", "Z-9999-2026", "https://example.test/2", "2026-12-14",
                  "2026-12-14T12:00:00+00:00", "v2"))
    conn.execute("INSERT INTO observation_version VALUES (?,?)", ("v2", json.dumps(later)))
    conn.commit(); conn.close()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall("2026-12-13")
    titles = [i["title"] for i in items]
    assert any("TREO" in t for t in titles), titles
    assert not any("Other device" in t for t in titles), titles
