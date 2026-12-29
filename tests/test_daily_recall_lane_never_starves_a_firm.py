"""P0 regression (2026-12-29, Z-0739-2027): the daily recall lane must not starve a firm.

The old lane kept at most RECALL_SURFACE=6 *distinct firms* ordered by first_observed_at DESC, so Mindray DS USA
(BeneVision CMS/DMS, Z-0739-2027, first observed 2026-12-25T11:43:50Z) ranked 16th in a 24-firm window and never
appeared in any brief. It also deduped by recalling_firm, which hid every other recall of the same company.
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_recall_regression", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)


def _make_db(root: Path, rows: list[tuple[str, str, str, dict]]) -> None:
    conn = sqlite3.connect(root / "radar.db")
    conn.execute(
        "CREATE TABLE observation (observation_id TEXT, source TEXT, official_identifier TEXT, source_url TEXT,"
        " published_at TEXT, first_observed_at TEXT, latest_version_id TEXT)"
    )
    conn.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    for i, (oid, ident, seen, payload) in enumerate(rows):
        conn.execute(
            "INSERT INTO observation VALUES (?,?,?,?,?,?,?)",
            (oid, "openfda_recall", ident, "https://example.test", payload.get("event_date_posted", ""), seen, f"v{i}"),
        )
        conn.execute("INSERT INTO observation_version VALUES (?,?)", (f"v{i}", json.dumps(payload)))
    conn.commit()
    conn.close()


def test_recall_lane_does_not_starve_a_firm_ranked_16th(tmp_path: Path, monkeypatch):
    rows = []
    for i in range(15):
        rows.append((
            f"o{i}", f"Z-{1000 + i}-2027", f"2026-12-26T{10 + i:02d}:00:00+00:00",
            {"event_date_posted": "2026-12-18", "recalling_firm": f"Firm {i}", "product_description": f"Device {i}",
             "product_res_number": f"Z-{1000 + i}-2027"},
        ))
    rows.append((
        "oM", "Z-0739-2027", "2026-12-25T11:43:50+00:00",
        {"event_date_posted": "2026-12-22", "recalling_firm": "Mindray DS USA, Inc.",
         "product_description": "BeneVision Central Monitoring System (CMS) / Distributed Monitoring System (DMS)",
         "product_res_number": "Z-0739-2027"},
    ))
    _make_db(tmp_path, rows)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall("2026-12-29")
    ids = {it["identifier"] for it in items}
    assert "recall:Z-0739-2027" in ids


def test_recall_lane_keeps_two_recalls_of_the_same_firm(tmp_path: Path, monkeypatch):
    rows = []
    for i in range(8):
        rows.append((
            f"o{i}", f"Z-{2000 + i}-2027", f"2026-12-27T10:{i:02d}:00+00:00",
            {"event_date_posted": "2026-12-20", "recalling_firm": f"Firm {i}", "product_description": f"Device {i}",
             "product_res_number": f"Z-{2000 + i}-2027"},
        ))
    rows.append(("oM1", "Z-0739-2027", "2026-12-25T11:43:50+00:00",
                 {"event_date_posted": "2026-12-22", "recalling_firm": "Mindray DS USA, Inc.",
                  "product_description": "BeneVision CMS", "product_res_number": "Z-0739-2027"}))
    rows.append(("oM2", "Z-0740-2027", "2026-12-25T12:00:00+00:00",
                 {"event_date_posted": "2026-12-22", "recalling_firm": "Mindray DS USA, Inc.",
                  "product_description": "BeneVision DMS", "product_res_number": "Z-0740-2027"}))
    _make_db(tmp_path, rows)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall("2026-12-29")
    mind = [it for it in items if it["company"] == "Mindray DS USA, Inc."]
    assert {it["identifier"] for it in mind} == {"recall:Z-0739-2027", "recall:Z-0740-2027"}


def test_recall_lane_orders_by_posted_date(tmp_path: Path, monkeypatch):
    rows = [
        ("o1", "Z-0001-2027", "2026-12-27T10:00:00+00:00",
         {"event_date_posted": "2026-12-18", "recalling_firm": "A", "product_description": "Old",
          "product_res_number": "Z-0001-2027"}),
        ("o2", "Z-0002-2027", "2026-12-25T10:00:00+00:00",
         {"event_date_posted": "2026-12-22", "recalling_firm": "B", "product_description": "New",
          "product_res_number": "Z-0002-2027"}),
    ]
    _make_db(tmp_path, rows)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall("2026-12-29")
    assert items[0]["published_raw"] == "2026-12-22"
    assert items[-1]["published_raw"] == "2026-12-18"
