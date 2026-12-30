"""Guarded historical cleanup of exact duplicate Evidence objects."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from medradar.intelligence.events.schema import Entity, Event, Evidence
from medradar.intelligence.events.store import EventStore
from tools.ops import repair_event_duplicate_evidence as repair


def _proof(url: str, quote: str, location: str = "paragraph 1", retrieved: str = "2026-12-01T00:00:00+00:00"):
    return {
        "url": url,
        "source_type": "test",
        "published_at": "2026-12-01",
        "quote": quote,
        "location": location,
        "retrieved_at": retrieved,
    }


A = _proof("https://example.invalid/a", "quote A")
A_LATER = _proof("https://example.invalid/a", "quote A", retrieved="2026-12-02T00:00:00+00:00")
B = _proof("https://example.invalid/a", "quote B")
C = _proof("https://example.invalid/a", "quote C", location="paragraph 2")
P = _proof("https://example.invalid/pma", "pma proof")
P_LATER = _proof("https://example.invalid/pma", "pma proof", retrieved="2026-12-03T00:00:00+00:00")
Q = _proof("https://example.invalid/pma", "pma second proof")
D = _proof("https://example.invalid/other", "quote A")


def _make_db(tmp_path: Path) -> Path:
    db = tmp_path / "radar.db"
    con = sqlite3.connect(db)
    con.execute(
        "CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, source_id TEXT, event_type TEXT, "
        "evidence_json TEXT, content_signature TEXT, updated_at TEXT)"
    )
    rows = [
        ("ev_a", "sec_edgar", "acquisition", [A, A_LATER, B], "sig-a", "2026-12-01T00:00:00+00:00"),
        ("ev_b", "openfda_pma", "regulatory_approval", [P, P_LATER, Q, _proof(P["url"], P["quote"])], "sig-b", "2026-12-02T00:00:00+00:00"),
        ("ev_distinct", "sec_edgar", "acquisition", [B, C, A], None, "2026-12-03T00:00:00+00:00"),
        ("ev_other_url", "sec_edgar", "acquisition", [A, D], "sig-other", "2026-12-04T00:00:00+00:00"),
        ("ev_invalid", "sec_edgar", "acquisition", "{not-json", None, "2026-12-05T00:00:00+00:00"),
        ("ev_nonlist", "sec_edgar", "acquisition", '{"url":"x"}', None, "2026-12-06T00:00:00+00:00"),
        ("ev_opaque", "other", "other", [A, "opaque", "opaque", {"url": "", "location": "", "quote": ""}, {"url": "", "location": "", "quote": ""}], None, "2026-12-07T00:00:00+00:00"),
    ]
    for event_id, source_id, event_type, evidence, signature, updated_at in rows:
        text = evidence if isinstance(evidence, str) else json.dumps(evidence, ensure_ascii=False)
        con.execute(
            "INSERT INTO intel_event VALUES(?,?,?,?,?,?)",
            (event_id, source_id, event_type, text, signature, updated_at),
        )
    con.commit()
    con.close()
    return db


def _rows(db: Path):
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT * FROM intel_event ORDER BY event_id").fetchall()
    finally:
        con.close()


def test_dry_run_is_read_only_and_plans_only_exact_duplicate_identity(tmp_path):
    db = _make_db(tmp_path)
    before_rows = _rows(db)
    before_hash = hashlib.sha256(db.read_bytes()).hexdigest()

    first = repair.run(db)
    second = repair.run(db)

    assert first["mode"] == "dry-run"
    assert first["scanned_events"] == 7
    assert first["changed_events"] == 2
    assert first["changed_items"] == 3
    assert first["changed_events_by_source"] == {"openfda_pma": 1, "sec_edgar": 1}
    assert first["removed_items_by_source"] == {"openfda_pma": 2, "sec_edgar": 1}
    assert first["changed_events_by_type"] == {"acquisition": 1, "regulatory_approval": 1}
    assert first["removed_items_by_type"] == {"acquisition": 1, "regulatory_approval": 2}
    assert first["invalid_json_events"] == 1
    assert first["nonlist_evidence_events"] == 1
    assert first["non_dict_items_preserved"] == 2
    assert first["blank_identity_items_preserved"] == 2
    assert len(first["plan_sha256"]) == 64
    assert first["plan_sha256"] == second["plan_sha256"]
    assert first["applied_events"] == first["applied_items"] == 0
    assert first["backup_path"] is None
    assert {(x["event_id"], x["before_items"], x["after_items"], tuple(x["removed_indexes"]))
            for x in first["sample_changes"]} == {
        ("ev_a", 3, 2, (1,)),
        ("ev_b", 4, 2, (1, 3)),
    }
    assert _rows(db) == before_rows
    assert hashlib.sha256(db.read_bytes()).hexdigest() == before_hash


def test_apply_requires_new_backup_and_reviewed_plan(tmp_path):
    db = _make_db(tmp_path)
    plan = repair.run(db)["plan_sha256"]
    with pytest.raises(ValueError, match="new backup"):
        repair.run(db, apply=True, expected_plan_sha256=plan)
    with pytest.raises(ValueError, match="expected-plan-sha256"):
        repair.run(db, apply=True, backup=tmp_path / "new.db")
    existing = tmp_path / "existing.db"
    existing.write_bytes(b"do not overwrite")
    with pytest.raises(FileExistsError, match="already exists"):
        repair.run(db, apply=True, backup=existing, expected_plan_sha256=plan)
    assert existing.read_bytes() == b"do not overwrite"


def test_apply_is_backed_up_guarded_and_idempotent(tmp_path):
    db = _make_db(tmp_path)
    before_rows = _rows(db)
    dry = repair.run(db)
    backup = tmp_path / "backups" / "before-evidence-dedupe.db"

    result = repair.run(
        db,
        apply=True,
        backup=backup,
        expected_plan_sha256=dry["plan_sha256"],
        reserve_bytes=0,
    )

    assert result["mode"] == "apply"
    assert result["applied_events"] == 2
    assert result["applied_items"] == 3
    assert result["content_signatures_cleared_for_resign"] == 2
    assert result["backup_quick_check"] == "ok"
    assert result["backup_path"] == str(backup)
    assert _rows(backup) == before_rows
    assert result["idempotent"] is True
    assert result["second_pass_changed_events"] == 0
    assert result["second_pass_changed_items"] == 0
    assert result["second_pass_plan_sha256"] == hashlib.sha256(b"[]").hexdigest()
    assert result["apply_timestamp_utc"]

    live = {row[0]: row for row in _rows(db)}
    for event_id in ("ev_a", "ev_b"):
        assert live[event_id][4] is None
        assert live[event_id][5] == result["apply_timestamp_utc"]
    assert [item["quote"] for item in json.loads(live["ev_a"][3])] == ["quote A", "quote B"]
    assert [item["quote"] for item in json.loads(live["ev_b"][3])] == ["pma proof", "pma second proof"]
    # No-change rows, malformed shapes, unknown items and blank identities stay byte-for-byte unchanged.
    for event_id in ("ev_distinct", "ev_other_url", "ev_invalid", "ev_nonlist", "ev_opaque"):
        assert live[event_id] == {row[0]: row for row in before_rows}[event_id]
    assert repair.run(db)["changed_events"] == 0


def test_stale_plan_refuses_before_creating_backup(tmp_path):
    db = _make_db(tmp_path)
    stale = repair.run(db)["plan_sha256"]
    con = sqlite3.connect(db)
    changed = [A, A_LATER, B, C]
    con.execute("UPDATE intel_event SET evidence_json=? WHERE event_id='ev_a'", (json.dumps(changed),))
    con.commit()
    con.close()
    before = _rows(db)
    backup = tmp_path / "must-not-exist.db"

    with pytest.raises(ValueError, match="plan SHA-256 mismatch"):
        repair.run(db, apply=True, backup=backup, expected_plan_sha256=stale, reserve_bytes=0)

    assert _rows(db) == before
    assert not backup.exists()


def test_insufficient_backup_space_refuses_before_backup_or_update(tmp_path, monkeypatch):
    db = _make_db(tmp_path)
    plan = repair.run(db)["plan_sha256"]
    before = _rows(db)
    backup = tmp_path / "no-space.db"
    monkeypatch.setattr(repair.shutil, "disk_usage", lambda _path: SimpleNamespace(free=0, total=1, used=1))

    with pytest.raises(RuntimeError, match="insufficient backup space"):
        repair.run(db, apply=True, backup=backup, expected_plan_sha256=plan, reserve_bytes=1024)

    assert _rows(db) == before
    assert not backup.exists()


def test_cli_json_dry_run_exposes_plan_digest(tmp_path, capsys):
    db = _make_db(tmp_path)
    assert repair.main(["--db", str(db), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "dry-run"
    assert payload["changed_events"] == 2
    assert payload["changed_items"] == 3
    assert len(payload["plan_sha256"]) == 64


def test_repaired_row_is_resigned_by_next_eventstore_upsert_without_duplicates(tmp_path):
    db = tmp_path / "events.db"
    proof = Evidence(
        url="https://example.invalid/pma",
        source_type="regulator",
        published_at="2026-12-01",
        quote="invented approval",
        location="openFDA device/pma",
        retrieved_at="2026-12-01T00:00:00+00:00",
    )
    event = Event(
        event_type="regulatory_approval",
        title="Example Devices Inc. 获批准 P999999",
        summary="invented",
        entities=[Entity(name="Example Devices Inc.", role="subject")],
        evidence=[proof],
        event_date="2026-12-01",
        status="announced",
        confidence=0.8,
        importance=0.5,
        extra={"pma_number": "P999999"},
    )
    with EventStore(db) as store:
        assert store.upsert(event, source_id="openfda_pma") == "inserted"
        duplicate_json = json.dumps([proof.to_dict(), proof.to_dict()], ensure_ascii=False)
        store.connection.execute(
            "UPDATE intel_event SET evidence_json=?, content_signature='legacy-duplicate-signature', "
            "updated_at='2026-12-01T00:00:00+00:00' WHERE event_id=?",
            (duplicate_json, event.event_id),
        )
        store.connection.commit()

    dry = repair.run(db)
    assert dry["changed_events"] == 1 and dry["changed_items"] == 1
    backup = tmp_path / "events-before-repair.db"
    applied = repair.run(db, apply=True, backup=backup, expected_plan_sha256=dry["plan_sha256"], reserve_bytes=0)
    assert applied["idempotent"] is True

    with EventStore(db) as store:
        row = store.connection.execute(
            "SELECT evidence_json, content_signature FROM intel_event WHERE event_id=?", (event.event_id,)
        ).fetchone()
        assert row["content_signature"] is None
        assert len(json.loads(row["evidence_json"])) == 1
        assert store.upsert(event, source_id="openfda_pma") == "updated"
        resigned = store.connection.execute(
            "SELECT evidence_json, content_signature FROM intel_event WHERE event_id=?", (event.event_id,)
        ).fetchone()
        assert resigned["content_signature"]
        assert len(json.loads(resigned["evidence_json"])) == 1
        assert store.upsert(event, source_id="openfda_pma") == "verified"
        final = store.connection.execute(
            "SELECT evidence_json FROM intel_event WHERE event_id=?", (event.event_id,)
        ).fetchone()
        assert len(json.loads(final["evidence_json"])) == 1
