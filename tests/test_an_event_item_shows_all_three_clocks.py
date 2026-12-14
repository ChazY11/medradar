"""Dot #926, round 348 — an event item must show three clocks, not two.

The list endpoint /api/radar/events returned `date` (when the thing happened) and `detected_at` (when we
saw it). It did not return `source_published_at` (when the source published it), although the column has
existed since the events store was created and round 347 filled it for recalls:

    TREO (Z-0611-2027)   event_date 2026-11-03 (firm initiated) · source_published_at 2026-12-04 (FDA
                         published) · first_detected_at 2026-12-11T15:07:44 (we saw it)

The fixture table here has the column; a second test covers the minimal fixture tables (which do not)
so the endpoint keeps working on them: it selects NULL AS source_published_at when the column is absent.
"""

from __future__ import annotations

import unittest

import pytest

try:  # fastapi is an optional extra
    from fastapi.testclient import TestClient
except ModuleNotFoundError:  # pragma: no cover
    raise unittest.SkipTest("fastapi is not installed (optional 'product' extra)")

from medradar.radar.api import RadarService, build_router
from medradar.radar.ledger import ObservationLedger


def _client(tmp_path, *, with_published: bool) -> TestClient:
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("openfda_recall", label="FDA", adapter_version="a1", cadence_hours=24)
    ledger.con.executescript(
        """
        CREATE TABLE IF NOT EXISTS intel_event (
            event_id TEXT PRIMARY KEY, event_type TEXT, status TEXT, title TEXT, summary TEXT,
            event_date TEXT, event_date_precision TEXT, first_detected_at TEXT, source_id TEXT,
            importance REAL, confidence REAL, evidence_json TEXT, extra_json TEXT
            %s
        );
        """ % (", source_published_at TEXT" if with_published else "")
    )
    if with_published:
        ledger.con.execute(
            "INSERT INTO intel_event (event_id, event_type, title, event_date, source_published_at,"
            " first_detected_at, source_id, importance, confidence, evidence_json, extra_json)"
            " VALUES ('ev1', 'safety_event', 'Bolton Medical Inc. 召回 TREO（Z-0611-2027）',"
            " '2026-11-03', '2026-12-04', '2026-12-11T15:07:44+00:00', 'openfda_recall', 0.7, 0.9,"
            " '[]', '{\"recall_number\": \"Z-0611-2027\"}')")
    else:
        ledger.con.execute(
            "INSERT INTO intel_event (event_id, event_type, title, event_date,"
            " first_detected_at, source_id, importance, confidence, evidence_json, extra_json)"
            " VALUES ('ev1', 'safety_event', 'Bolton Medical Inc. 召回 TREO（Z-0611-2027）',"
            " '2026-11-03', '2026-12-11T15:07:44+00:00', 'openfda_recall', 0.7, 0.9, '[]', '{}')")
    ledger.con.commit()
    service = RadarService(str(tmp_path))
    return TestClient(build_router(service))


def test_an_event_item_carries_the_published_date_and_the_detected_date(tmp_path):
    client = _client(tmp_path, with_published=True)
    got = client.get("/api/radar/events", params={"days": 3650, "limit": 20}).json()
    item = got["items"][0]
    assert item["date"] == "2026-11-03", "发生日 = 厂商发起日"
    assert item["source_published_at"] == "2026-12-04", "发布日 = FDA 挂牌日"
    assert item["detected_at"] == "2026-12-11T15:07:44+00:00", "发现日 = 本站首次见到"


def test_a_table_without_the_column_still_answers(tmp_path):
    client = _client(tmp_path, with_published=False)
    got = client.get("/api/radar/events", params={"days": 3650, "limit": 20})
    assert got.status_code == 200
    assert got.json()["items"][0]["source_published_at"] is None


def test_the_event_card_names_the_published_date_separately():
    import pathlib

    front = (pathlib.Path(__file__).resolve().parents[1]
             / "medradar" / "radar" / "front.py").read_text(encoding="utf-8")
    assert "source_published_at" in front
    assert "const published" in front
    assert "发布 ${" in front
