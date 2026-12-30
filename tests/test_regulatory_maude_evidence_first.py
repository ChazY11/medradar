"""Broad regulatory MAUDE events must have observation evidence before publication.

Production audit 2026-12-30: the routine MAUDE collector is scoped to29 taxonomy
product codes, while tools/ops/scan_regulatory.py read a wider official window
and wrote events directly through EventStore. All199 unpaired MAUDE events were
outside those29 codes and were actively re-verified by that scanner.

This regression uses a real temporary EventStore + ObservationLedger and the real
MaudeAdapter/RuleMapper with a canned out-of-scope (QBJ) official report.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import sqlite3

import pytest

from medradar.intelligence.events import regulatory
from medradar.intelligence.events.regulatory import WindowResult
from medradar.intelligence.events.store import EventStore
from medradar.radar.adapters.maude import MaudeAdapter
from medradar.radar.ledger import ObservationLedger
from medradar.radar.taxonomy import load_taxonomy
from tools.ops import scan_regulatory as sr
from tools.ops.event_observation_pairing import pairing

KEY = "51500791"


def _raw(key=KEY):
    return {
        "mdr_report_key": key,
        "report_number": f"2954323-2026-{key[-6:]}",
        "event_type": "Malfunction",
        "date_of_event": "20261120",
        "date_received": "20261130",
        "date_added": "20261201",
        "manufacturer_name": "OUT OF SCOPE MEDICAL",
        "product_problems": ["Failure to operate"],
        "type_of_report": ["Initial"],
        # QBJ is intentionally outside the routine collector's taxonomy allow-list.
        "device": [{
            "brand_name": "Wide Signal Monitor", "generic_name": "Patient Monitor",
            "manufacturer_d_name": "OUT OF SCOPE MEDICAL", "model_number": "W1",
            "device_report_product_code": "QBJ",
        }],
        "mdr_text": [{"text_type_code": "Description of Event or Problem", "text": "Alarm stopped."}],
    }


def _canned(raws=None):
    rows = [_raw()] if raws is None else raws
    events = regulatory._events_from_maude(rows, window=60)
    windows = [
        WindowResult(endpoint="510k", rows=[], window_days=60, frontier=None),
        WindowResult(endpoint="pma", rows=[], window_days=60, frontier=None),
        WindowResult(endpoint="recall", rows=[], window_days=60, frontier=None),
        WindowResult(endpoint="event", rows=rows, window_days=60, frontier="20261130"),
    ]
    return events, windows


def _db(tmp_path):
    db = tmp_path / "radar.db"
    ObservationLedger(db).close()
    with EventStore(db):
        pass
    return db


def _rows(db, sql, params=()):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in con.execute(sql, params)]
    finally:
        con.close()


def test_out_of_scope_maude_event_is_persisted_only_with_matching_observation(tmp_path, monkeypatch):
    assert "QBJ" not in MaudeAdapter(load_taxonomy()).product_codes
    db = _db(tmp_path)
    monkeypatch.setattr(sr.regulatory, "collect", lambda **kwargs: _canned())
    started = datetime.now(timezone.utc).replace(microsecond=0).isoformat()

    assert sr.main(["--store", str(db)]) == 0
    events = _rows(db, "SELECT event_id,source_id,title,evidence_json FROM intel_event")
    assert len(events) == 1 and events[0]["source_id"] == "openfda_maude"
    assert KEY in events[0]["title"] and KEY in events[0]["evidence_json"]

    observations = _rows(
        db, "SELECT source,source_record_id,observation_origin,discovery_phase,first_observed_at,published_at FROM observation")
    assert len(observations) == 1
    obs = observations[0]
    assert obs["source"] == "openfda_maude" and obs["source_record_id"] == "mdr:" + KEY
    assert obs["observation_origin"] == "LIVE" and obs["first_observed_at"] >= started
    assert obs["published_at"] == "2026-12-01"

    runs = _rows(db, "SELECT status,trigger,counters_json,errors_json FROM sync_run WHERE source='openfda_maude' AND trigger='regulatory_scan'")
    assert len(runs) == 1 and runs[0]["status"] == "OK" and json.loads(runs[0]["errors_json"]) == []
    assert json.loads(runs[0]["counters_json"]) == {
        "records_seen": 1, "records_new": 1, "records_updated": 0, "records_unchanged": 0, "records_failed": 0}

    pair = pairing(str(db))
    assert (pair["events"], pair["paired_total"], pair["unpaired_total"]) == (1, 1, 0)
    assert pair["paired_by_method"] == {"id_only": 1, "url_only": 0, "both": 0}

    # A repeated broad scan is idempotent: the observation stays one row,
    # unchanged through the normal ledger path, while the event is verified.
    assert sr.main(["--store", str(db)]) == 0
    assert len(_rows(db, "SELECT 1 FROM observation")) == 1
    assert len(_rows(db, "SELECT 1 FROM intel_event")) == 1
    runs = _rows(db, "SELECT status,counters_json FROM sync_run WHERE source='openfda_maude' AND trigger='regulatory_scan' ORDER BY started_at")
    assert len(runs) == 2 and all(r["status"] == "OK" for r in runs)
    assert json.loads(runs[1]["counters_json"])["records_unchanged"] == 1
    assert json.loads(runs[1]["counters_json"])["records_new"] == 0


def test_observation_failure_blocks_publication_of_the_event(tmp_path, monkeypatch):
    db = _db(tmp_path)
    monkeypatch.setattr(sr.regulatory, "collect", lambda **kwargs: _canned())

    def fail(*args, **kwargs):
        raise RuntimeError("injected observation failure")

    monkeypatch.setattr(ObservationLedger, "record_observation", fail)
    with pytest.raises(RuntimeError, match="no events were written"):
        sr.main(["--store", str(db)])

    assert _rows(db, "SELECT 1 FROM intel_event") == []
    assert _rows(db, "SELECT 1 FROM observation") == []
    runs = _rows(db, "SELECT status,counters_json,errors_json FROM sync_run WHERE source='openfda_maude'")
    assert len(runs) == 1 and runs[0]["status"] == "PARTIAL"
    assert json.loads(runs[0]["counters_json"])["records_failed"] == 1
    errors = json.loads(runs[0]["errors_json"])
    assert errors[0]["mdr_report_key"] == KEY and "injected observation failure" in errors[0]["error"]


def test_one_failed_report_blocks_all_events_after_earlier_observation(tmp_path, monkeypatch):
    db = _db(tmp_path)
    second_key = "51506329"
    raws = [_raw(), _raw(second_key)]
    monkeypatch.setattr(sr.regulatory, "collect", lambda **kwargs: _canned(raws))
    original = ObservationLedger.record_observation
    calls = {"n": 0}

    def fail_second(self, *args, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("injected second-report failure")
        return original(self, *args, **kwargs)

    monkeypatch.setattr(ObservationLedger, "record_observation", fail_second)
    with pytest.raises(RuntimeError, match="no events were written"):
        sr.main(["--store", str(db)])

    # Evidence-first may retain the first report, but it must not publish any
    # event from this run while the second cited report is missing.
    observations = _rows(db, "SELECT source_record_id FROM observation ORDER BY source_record_id")
    assert observations == [{"source_record_id": "mdr:" + KEY}]
    assert _rows(db, "SELECT 1 FROM intel_event") == []
    runs = _rows(db, "SELECT status,counters_json,errors_json FROM sync_run WHERE source='openfda_maude'")
    assert len(runs) == 1 and runs[0]["status"] == "PARTIAL"
    assert json.loads(runs[0]["counters_json"]) == {
        "records_seen": 2, "records_new": 1, "records_updated": 0, "records_unchanged": 0, "records_failed": 1}
    errors = json.loads(runs[0]["errors_json"])
    assert errors[0]["mdr_report_key"] == second_key and "injected second-report failure" in errors[0]["error"]
