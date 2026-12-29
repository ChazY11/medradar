"""Bounded recall-only backfill is read-only by default and restores on partial failure."""
from __future__ import annotations

from datetime import date
import json
from pathlib import Path

import pytest

from medradar.intelligence.events.regulatory import WindowResult
from medradar.intelligence.events.store import EventStore
from tools.ops import backfill_fda_recall_window as bf

SINCE, UNTIL = date(2026, 10, 1), date(2026, 10, 20)


def _row(number, day, firm):
    return {
        "product_res_number": number, "event_date_initiated": day, "event_date_posted": day,
        "recalling_firm": firm, "product_description": f"Device {number}",
        "root_cause_description": "test cause", "res_event_number": "99843", "cfres_id": "222721",
    }


ROWS = [_row("Z-0002-2027", "2026-10-10", "ACME MEDICAL"),
        _row("Z-0004-2027", "2026-10-01", "BETA DEVICES")]


def _fake_collect(*args, **kwargs):
    return WindowResult(endpoint="recall", rows=ROWS, window_days=20, frontier="2026-10-20")


def _numbers(path):
    con = __import__("sqlite3").connect(path)
    try:
        return {json.loads(raw)["recall_number"] for (raw,) in con.execute(
            "SELECT extra_json FROM intel_event WHERE source_id='openfda_recall'")}
    finally:
        con.close()


def test_dry_run_lists_only_missing_and_is_byte_readonly(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    events = bf.regulatory._events_from_recall(ROWS, window=20)
    with EventStore(db) as store:
        assert store.upsert(events[0], source_id="openfda_recall") == "inserted"
    before = db.read_bytes()
    monkeypatch.setattr(bf.regulatory, "collect_endpoint", _fake_collect)
    result = bf.run(db, SINCE, UNTIL)
    assert result["mode"] == "dry-run" and result["db_written"] is False
    assert (result["official_rows"], result["events_built"], result["unique_official_recall_numbers"]) == (2, 2, 2)
    assert result["already_present_official_ids"] == 1
    assert result["missing_official_ids"] == ["Z-0004-2027"]
    assert result["backup_path"] is None and result["inserted"] == 0
    assert db.read_bytes() == before


def test_apply_only_inserts_missing_with_real_detection_time_and_backup(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    events = bf.regulatory._events_from_recall(ROWS, window=20)
    with EventStore(db) as store:
        store.upsert(events[0], source_id="openfda_recall")
    con = __import__("sqlite3").connect(db)
    old = con.execute("SELECT event_id,first_detected_at FROM intel_event").fetchall()
    con.close()
    monkeypatch.setattr(bf.regulatory, "collect_endpoint", _fake_collect)
    backup = tmp_path / "before.sqlite"
    result = bf.run(db, SINCE, UNTIL, apply=True, backup=backup)
    assert result["backup_quick_check"] == "ok" and backup.is_file()
    assert (result["inserted"], result["updated"], result["verified"], result["missing_after"]) == (1, 0, 0, 0)
    assert result["idempotent"] is True and _numbers(db) == {"Z-0002-2027", "Z-0004-2027"}
    con = __import__("sqlite3").connect(db)
    rows = dict(con.execute("SELECT event_id,first_detected_at FROM intel_event").fetchall())
    con.close()
    assert all(rows[eid] == first for eid, first in old), "existing event was not modified"
    new_id = next(iter(set(rows) - {eid for eid, _ in old}))
    assert rows[new_id] >= "2026-12-29", "new detection uses actual run time, not historical fabrication"
    bcon = __import__("sqlite3").connect(backup)
    assert bcon.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0] == 1
    bcon.close()
    second = bf.run(db, SINCE, UNTIL, apply=True, backup=tmp_path / "second.sqlite")
    assert second["missing_official_ids_count"] == 0 and second["inserted"] == 0
    assert second["idempotent"] is True and not (tmp_path / "second.sqlite").exists()


def test_partial_write_failure_restores_backup(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    with EventStore(db):
        pass
    monkeypatch.setattr(bf.regulatory, "collect_endpoint", _fake_collect)
    original = EventStore.upsert
    calls = {"n": 0}

    def flaky(self, event, **kwargs):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("injected second insert failure")
        return original(self, event, **kwargs)

    monkeypatch.setattr(EventStore, "upsert", flaky)
    backup = tmp_path / "before.sqlite"
    with pytest.raises(RuntimeError, match="backup restored"):
        bf.run(db, SINCE, UNTIL, apply=True, backup=backup)
    assert calls["n"] == 2 and _numbers(db) == set()
    assert bf._quick_check(backup) == "ok"


def test_cli_requires_paired_backup_and_apply(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    with EventStore(db):
        pass
    with pytest.raises(SystemExit):
        bf.main(["--db", str(db), "--since", "2026-10-01", "--until", "2026-10-20", "--apply"])
    with pytest.raises(SystemExit):
        bf.main(["--db", str(db), "--since", "2026-10-01", "--until", "2026-10-20",
                 "--backup", str(tmp_path / "unused.sqlite")])
    assert not (tmp_path / "unused.sqlite").exists()
