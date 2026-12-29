# -*- coding: utf-8 -*-
"""PHASE III Round 21 — fault and load simulations for the daily FDA recall lane.

The P0 (Z-0739-2027) was a starvation bug: six firms by first-observed time hid everything else. These simulations
pin the behaviour under the failure/load shapes the founder asked about, using synthetic radar.db fixtures and
the real tools/daily_collect.py source_openfda_recall() function (no network, no production data):

  1. 50 different firms all posting on the same day -> all 50 recalls survive (no firm quota / cap below 200);
  2. one firm with 10 recalls among 20 other firms -> all 10 kept (dedupe is by recall number, not by firm);
  3. the same recall number ingested twice (newer observation + older duplicate) -> one item, newest kept;
  4. 30 model codes inside ONE event's product description -> one item titled by the product line only;
  5. late ingestion: first seen 2026-12-28 but officially posted 2026-12-22 -> kept inside the 7-day lookback and
     published_raw is the official posted date, not our discovery date;
  6. an observation older than the lookback window does not leak into today's recall lane;
  7. store outage shapes: empty DB, missing radar.db, corrupt radar.db -> [] without raising (no invented rows).
"""
from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("daily_collect_recall_fault_sim", ROOT / "tools" / "daily_collect.py")
daily = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(daily)

SINCE = "2026-12-29"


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


def _row(i: int, *, ident: str, seen: str, posted: str = "2026-12-22", firm: str = "", product: str = "Device") -> tuple[str, str, str, dict]:
    return (f"o{i}", ident, seen, {"event_date_posted": posted, "recalling_firm": firm or f"Firm {i}",
                                     "product_description": product, "product_res_number": ident,
                                     "reason_for_recall": "Software design"})


def test_fifty_firms_posting_on_the_same_day_all_survive(tmp_path, monkeypatch):
    rows = [_row(i, ident=f"Z-{3000 + i}-2027", seen=f"2026-12-29T{i % 24:02d}:{i:02d}:00+00:00", firm=f"Firm {i:02d}") for i in range(50)]
    _make_db(tmp_path, rows)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall(SINCE)
    assert len(items) == 50
    assert {it["company"] for it in items} == {f"Firm {i:02d}" for i in range(50)}
    assert {it["identifier"] for it in items} == {f"recall:Z-{3000 + i}-2027" for i in range(50)}
    assert all(it["published_raw"] == "2026-12-22" for it in items)


def test_one_firm_with_ten_recalls_is_not_collapsed_to_one(tmp_path, monkeypatch):
    rows = [_row(i, ident=f"Z-{4000 + i}-2027", seen=f"2026-12-27T10:{i:02d}:00+00:00", firm="Heavy Recall Firm") for i in range(10)]
    rows += [_row(100 + i, ident=f"Z-{4100 + i}-2027", seen=f"2026-12-27T11:{i:02d}:00+00:00", firm=f"Other {i}") for i in range(20)]
    _make_db(tmp_path, rows)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall(SINCE)
    assert len(items) == 30
    heavy = [it for it in items if it["company"] == "Heavy Recall Firm"]
    assert len(heavy) == 10 and {it["identifier"] for it in heavy} == {f"recall:Z-{4000 + i}-2027" for i in range(10)}


def test_duplicate_ingestion_of_the_same_recall_number_yields_one_item_newest_kept(tmp_path, monkeypatch):
    rows = [
        _row(1, ident="Z-5000-2027", seen="2026-12-28T09:00:00+00:00", firm="Dup Firm"),
        _row(2, ident="Z-5000-2027-OLD", seen="2026-12-24T09:00:00+00:00", firm="Dup Firm"),
    ]
    # the older copy carries the same official recall number inside its payload (as openFDA records do)
    rows[1][3]["product_res_number"] = "Z-5000-2027"
    _make_db(tmp_path, rows)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall(SINCE)
    assert len(items) == 1
    assert items[0]["identifier"] == "recall:Z-5000-2027"       # newest observation survives
    assert items[0]["company"] == "Dup Firm"


def test_thirty_models_inside_one_event_remain_one_event_with_product_line_title(tmp_path, monkeypatch):
    models = ", ".join(f"M{i:02d}" for i in range(1, 31))
    product = "Patient Monitor X1;\nModel/Catalog Number: " + models
    rows = [_row(1, ident="Z-6000-2027", seen="2026-12-26T10:00:00+00:00", firm="Acme Monitor Corp", product=product)]
    _make_db(tmp_path, rows)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall(SINCE)
    assert len(items) == 1
    it = items[0]
    assert it["title"] == "FDA 召回：Acme Monitor Corp — Patient Monitor X1"
    assert "M01" not in it["title"] and "M30" not in it["title"]
    assert it["identifier"] == "recall:Z-6000-2027"


def test_late_ingestion_keeps_the_official_posted_date_not_our_discovery_date(tmp_path, monkeypatch):
    row = _row(1, ident="Z-7000-2027", seen="2026-12-28T23:30:00+00:00", posted="2026-12-22", firm="Late Firm")
    row[3]["event_date_initiated"] = "2026-12-20"
    row[3]["reason_for_recall"] = "Software design"
    _make_db(tmp_path, [row])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    items = daily.source_openfda_recall(SINCE)
    assert len(items) == 1
    assert items[0]["published_raw"] == "2026-12-22"
    assert "2026-12-28" not in items[0]["published_raw"]
    assert "厂商发起：2026-12-20" in items[0]["summary"] and "召回原因：Software design" in items[0]["summary"]


def test_observation_older_than_lookback_does_not_leak_into_todays_lane(tmp_path, monkeypatch):
    old = _row(1, ident="Z-8000-2027", seen="2026-12-10T10:00:00+00:00", posted="2026-12-22", firm="Old Obs")
    _make_db(tmp_path, [old])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    assert daily.source_openfda_recall(SINCE) == []


def test_store_outage_shapes_return_empty_without_raising(tmp_path, monkeypatch):
    # empty store (schema present, no observations)
    empty = tmp_path / "empty"; empty.mkdir()
    _make_db(empty, [])
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(empty))
    assert daily.source_openfda_recall(SINCE) == []
    # missing store
    missing = tmp_path / "missing"; missing.mkdir()
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(missing))
    assert daily.source_openfda_recall(SINCE) == []
    # corrupt store (not a sqlite database) — an unreadable store reports nothing, never an invented recall
    corrupt = tmp_path / "corrupt"; corrupt.mkdir()
    (corrupt / "radar.db").write_bytes(b"this is not a sqlite database" * 100)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(corrupt))
    assert daily.source_openfda_recall(SINCE) == []
