"""MAUDE gap backfill: read-only by default, recoverable on partial failure.

Production read-only census on 2026-12-30 found 199 distinct unpaired MAUDE MDR
keys and all 199/199 remained retrievable from openFDA.  These tests use a real
temporary ledger and the real MaudeAdapter/RuleMapper with a canned official
payload, so apply/rollback behavior is exercised without network or production
writes.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone

import pytest

from medradar.radar.ledger import ObservationLedger
from tools.ops import maude_backfill as mb

KEY1 = "50086458"
KEY2 = "50086459"


def _event(key: str) -> str:
    return json.dumps([{
        "url": f"https://api.fda.gov/device/event.json?search=mdr_report_key:{key}",
        "quote": f"mdr_report_key={key} date_received=20261005",
    }])


def _seed(tmp_path):
    db = tmp_path / "radar.db"
    ledger = ObservationLedger(db, create=True)
    ledger.close()
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE intel_event (event_id TEXT PRIMARY KEY, event_type TEXT, evidence_json TEXT,"
        " title TEXT, source_id TEXT)")
    for key in (KEY1, KEY2):
        con.execute(
            "INSERT INTO intel_event VALUES (?,?,?,?,?)",
            ("ev_" + key, "safety_event", _event(key), f"Manufacturer MDR {key}", "openfda_maude"))
    con.commit()
    con.close()
    return db


def _raw(key: str) -> dict:
    return {
        "mdr_report_key": key,
        "report_number": "3012345678-2026-00001",
        "event_type": "Injury",
        "date_of_event": "20261001",
        "date_received": "20261005",
        "date_added": "20261101",
        "manufacturer_name": "ACME MEDICAL",
        "product_problems": ["Failure to operate"],
        "type_of_report": ["Initial"],
        "device": [{
            "brand_name": "ACME Monitor",
            "generic_name": "Patient Monitor",
            "manufacturer_d_name": "ACME MEDICAL",
            "model_number": "A1",
            "device_report_product_code": "BZK",
        }],
        "mdr_text": [{
            "text_type_code": "Description of Event or Problem",
            "text": "The monitor stopped alarming during use.",
        }],
    }


def _count(db, table):
    con = sqlite3.connect(db)
    try:
        return con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    finally:
        con.close()


def test_dry_run_is_default_lists_unique_gaps_and_does_not_write_or_fetch(tmp_path, capsys):
    db = _seed(tmp_path)
    # Duplicate reference to the same MDR must not become two planned writes.
    con = sqlite3.connect(db)
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?)",
                ("ev_dup", "safety_event", _event(KEY1), "duplicate reference", "openfda_maude"))
    con.commit()
    con.close()
    before = db.read_bytes()

    def explode(_key):
        raise AssertionError("default dry-run must not contact upstream")

    result = mb.run(tmp_path, fetcher=explode)
    assert result["mode"] == "dry-run" and result["db_written"] is False
    assert result["planned_keys"] == [KEY1, KEY2]
    assert (result["pending_before"], result["planned"], result["missing_after"]) == (2, 2, 2)
    assert result["backup_path"] is None and result["records_new"] == 0
    assert db.read_bytes() == before

    assert mb.main(["--radar-dir", str(tmp_path), "--json"]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["mode"] == "dry-run" and output["planned_keys"] == [KEY1, KEY2]
    assert db.read_bytes() == before


def test_apply_inserts_only_missing_as_backfilled_with_real_time_and_verified_backup(tmp_path):
    db = _seed(tmp_path)
    backup = tmp_path / "radar.before-maude.db"
    started = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    calls = []

    def fetch(key):
        calls.append(key)
        return _raw(key)

    result = mb.run(tmp_path, apply=True, backup=backup, sleep=0, fetcher=fetch)
    assert calls == [KEY1, KEY2]
    assert result["mode"] == "apply" and result["db_written"] is True
    assert result["backup_path"] == str(backup.resolve()) and result["backup_quick_check"] == "ok"
    assert (result["records_seen"], result["records_new"], result["records_updated"],
            result["records_unchanged"], result["records_failed"]) == (2, 2, 0, 0, 0)
    assert (result["pending_before"], result["missing_after"], result["idempotent"]) == (2, 0, True)
    assert mb._quick_check(db) == "ok" and backup.is_file()
    assert _count(backup, "observation") == 0 and _count(backup, "sync_run") == 0

    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in con.execute(
            "SELECT source,source_record_id,observation_origin,backfill_reason,discovery_phase,"
            "first_observed_at,ingested_at,published_at FROM observation ORDER BY source_record_id")]
        run = dict(con.execute("SELECT status,counters_json,errors_json FROM sync_run").fetchone())
        events = con.execute("SELECT count(*) FROM intel_event").fetchone()[0]
    finally:
        con.close()
    assert [r["source_record_id"] for r in rows] == ["mdr:" + KEY1, "mdr:" + KEY2]
    assert all(r["source"] == "openfda_maude" and r["observation_origin"] == "BACKFILLED" for r in rows)
    assert all(r["backfill_reason"] == mb.REASON and r["discovery_phase"] == "HISTORICAL_BACKFILL" for r in rows)
    assert all(r["first_observed_at"] >= started and r["ingested_at"] == r["first_observed_at"] for r in rows)
    assert all(r["published_at"] == "2026-11-01" for r in rows)
    assert run["status"] == "OK" and json.loads(run["errors_json"]) == []
    assert json.loads(run["counters_json"]) == {
        "records_seen": 2, "records_new": 2, "records_updated": 0, "records_unchanged": 0, "records_failed": 0,
    }
    assert events == 2, "backfill must not modify or duplicate existing intel_event rows"

    # Second call is an honest no-op; it neither fetches nor creates another backup.
    second_backup = tmp_path / "second.db"
    second = mb.run(tmp_path, apply=True, backup=second_backup, sleep=0, fetcher=lambda _: (_ for _ in ()).throw(AssertionError("no fetch")))
    assert second["db_written"] is False and second["records_new"] == 0
    assert second["pending_before"] == 0 and second["idempotent"] is True
    assert second["backup_path"] is None and not second_backup.exists()


def test_partial_failure_restores_backup_and_leaves_no_partial_observation_or_run(tmp_path):
    db = _seed(tmp_path)
    backup = tmp_path / "before.sqlite"
    calls = []

    def fetch(key):
        calls.append(key)
        return _raw(key) if key == KEY1 else None

    with pytest.raises(RuntimeError, match="backup restored") as error:
        mb.run(tmp_path, apply=True, backup=backup, sleep=0, fetcher=fetch)
    assert "upstream returned nothing for mdr:" + KEY2 in str(error.value)
    assert calls == [KEY1, KEY2]
    assert mb._quick_check(db) == "ok" and mb._quick_check(backup) == "ok"
    assert _count(db, "observation") == 0, "first inserted record must be rolled back"
    assert _count(db, "sync_run") == 0, "failed run row must be rolled back"
    assert _count(db, "intel_event") == 2
    assert mb.unpaired_maude_keys(db) == [KEY1, KEY2]


def test_wrong_upstream_report_is_rejected_and_rolled_back(tmp_path):
    db = _seed(tmp_path)
    backup = tmp_path / "before.sqlite"
    wrong = dict(_raw(KEY1), mdr_report_key="99999999")
    with pytest.raises(RuntimeError, match="different mdr_report_key.*backup restored"):
        mb.run(tmp_path, apply=True, backup=backup, limit=1, sleep=0, fetcher=lambda _key: wrong)
    assert _count(db, "observation") == 0 and _count(db, "sync_run") == 0
    assert backup.is_file() and mb._quick_check(backup) == "ok"


def test_cli_requires_explicit_apply_and_new_backup_path(tmp_path):
    db = _seed(tmp_path)
    before = db.read_bytes()
    unused = tmp_path / "unused.sqlite"
    with pytest.raises(SystemExit):
        mb.main(["--radar-dir", str(tmp_path), "--apply"])
    with pytest.raises(SystemExit):
        mb.main(["--radar-dir", str(tmp_path), "--backup", str(unused)])
    existing = tmp_path / "existing.sqlite"
    existing.write_bytes(b"sentinel")
    with pytest.raises(FileExistsError):
        mb.run(tmp_path, apply=True, backup=existing, fetcher=lambda _: _raw(KEY1))
    assert existing.read_bytes() == b"sentinel" and not unused.exists()
    assert db.read_bytes() == before
