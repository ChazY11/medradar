# -*- coding: utf-8 -*-
"""Real Chrome 2026-12-29: K250854 link on the Comen company page -> /answer said "四条线都没有命中".
The radar 510(k) observation exists and /device answers; the devices lane now looks the identifier up there."""
import json
import sqlite3
from pathlib import Path

from medradar.radar.answer import search


def _seed_radar(root: Path):
    con = sqlite3.connect(root / "radar.db")
    con.execute("CREATE TABLE observation (observation_id TEXT, source TEXT, source_record_id TEXT, record_type TEXT,"
                " official_identifier TEXT, title TEXT, source_url TEXT, first_observed_at TEXT, published_at TEXT, latest_version_id TEXT)")
    con.execute("CREATE TABLE observation_version (version_id TEXT, payload TEXT)")
    payload = {"applicant": "Shenzhen Comen Medical Instruments Co.,Ltd", "device_name": "Multi-parameter Patient Monitor (N10)",
               "decision_date": "2025-12-17", "product_code": "MHX", "k_number": "K250854"}
    con.execute("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?)",
                ("obs510", "openfda_device", "510k:K250854", "510k", "K250854", "Multi-parameter Patient Monitor (N10)",
                 "https://api.fda.gov/device/510k.json?search=k_number:K250854", "2026-11-17T00:14:17+00:00", "2025-12-17", "v1"))
    con.execute("INSERT INTO observation_version VALUES (?,?)", ("v1", json.dumps(payload)))
    con.commit(); con.close()


def _seed_reference(db: Path):
    con = sqlite3.connect(db)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS udi_company (labeler_duns TEXT, company_name TEXT, device_count INTEGER);
    CREATE TABLE IF NOT EXISTS udi_device (di TEXT, brand_name TEXT, version_or_model TEXT, company_name TEXT, labeler_duns TEXT);
    CREATE TABLE IF NOT EXISTS udi_premarket (submission_number TEXT);
    CREATE TABLE IF NOT EXISTS trial (query_key TEXT, nct_id TEXT, lead_sponsor TEXT, title TEXT, status TEXT, phase TEXT,
        study_type TEXT, start_date TEXT, completion_date TEXT, enrollment INTEGER, interventions TEXT, countries TEXT);
    CREATE TABLE IF NOT EXISTS paper_meta (paper_id TEXT, title TEXT, journal TEXT, published_at TEXT);
    CREATE TABLE IF NOT EXISTS bulk_patent (patent_id TEXT PRIMARY KEY, title TEXT, patent_date TEXT, patent_type TEXT);
    CREATE TABLE IF NOT EXISTS bulk_patent_assignee (patent_id TEXT, assignee_id TEXT, organization TEXT, organization_norm TEXT, assignee_type TEXT);
    """)
    con.commit(); con.close()


def test_answer_devices_lane_finds_a_radar_510k_clearance_by_identifier(tmp_path, monkeypatch):
    from medradar.radar.reference import UdiReference

    _seed_radar(tmp_path)
    ref = tmp_path / "reference.db"
    _seed_reference(ref)
    monkeypatch.setenv("MEDRADAR_RADAR_DIR", str(tmp_path))
    store = UdiReference(ref)
    out = search(store, "K250854")
    lane = next(l for l in out["lanes"] if l["key"] == "devices")
    assert lane["total"] == 1, lane
    row = lane["rows"][0]
    assert "Multi-parameter Patient Monitor (N10)" in row["title"]
    assert "Shenzhen Comen Medical Instruments" in row["extra"] and "510(k) 批文" in row["extra"]
    assert row["href"] == "/device?query=K250854"
    # a number that is not in either store still reports zero rather than inventing a hit
    none = search(store, "K000000")
    lane0 = next(l for l in none["lanes"] if l["key"] == "devices")
    assert lane0["total"] == 0
