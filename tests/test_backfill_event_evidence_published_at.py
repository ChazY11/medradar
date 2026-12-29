"""Deterministic legacy evidence publication-time migration is narrow, backed up and idempotent."""
from __future__ import annotations

import json
import sqlite3

import pytest

from tools.ops import backfill_event_evidence_published_at as bf


def _ev(source_type, published, suffix):
    return {"url": f"https://example.test/{suffix}", "source_type": source_type,
            "published_at": published, "quote": "stored quote", "location": "row"}


def _fixture(path):
    con = sqlite3.connect(path)
    con.execute("""CREATE TABLE intel_event(
        event_id TEXT PRIMARY KEY, source_id TEXT, evidence_json TEXT,
        source_published_at TEXT, extra_json TEXT, content_signature TEXT, updated_at TEXT)""")
    rows = [
        ("m1", "openfda_maude", json.dumps([_ev("openfda_maude", "20261005", "m1a"), _ev("openfda_maude", "20261130", "m1b")]),
         "2026-10-05", "{}", "sig-m1", "old"),
        ("m2", "openfda_maude", json.dumps([_ev("openfda_maude", "2026-10-05", "m2")]),
         "2026-10-05", "{}", "sig-m2", "old"),
        ("m3", "openfda_maude", json.dumps([_ev("openfda_maude", "20261340", "m3")]),
         "2026-10-05", "{}", "sig-m3", "old"),
        ("p1", "usaspending_procurement", json.dumps([_ev("usaspending", "2026-12-08T12:18:34Z", "p1")]),
         "2026-10-20T07:51:41Z", json.dumps({"latency_basis": "lower_bound_from_fpds_last_modified"}), "sig-p1", "old"),
        ("p2", "usaspending_procurement", json.dumps([_ev("usaspending", "2026-10-20T07:51:41Z", "p2")]),
         "2026-10-20T07:51:41Z", json.dumps({"latency_basis": "lower_bound_from_fpds_last_modified"}), "sig-p2", "old"),
        ("p3", "usaspending_procurement", json.dumps([_ev("usaspending", "2026-12-08T12:18:34Z", "p3")]),
         None, json.dumps({"latency_basis": "lower_bound_from_fpds_last_modified"}), "sig-p3", "old"),
        ("p4", "usaspending_procurement", json.dumps([_ev("usaspending", "2026-12-08T12:18:34Z", "p4")]),
         "2026-10-20T07:51:41Z", "{}", "sig-p4", "old"),
        ("t1", "uspto_patents", json.dumps([_ev("patent_registry", None, "t1")]),
         "2026-12-02", json.dumps({"date_basis": "patent_date"}), "sig-t1", "old"),
        ("t2", "uspto_patents", json.dumps([_ev("patent_registry", "2026-12-01", "t2")]),
         "2026-12-02", json.dumps({"date_basis": "patent_date"}), "sig-t2", "old"),
        ("t3", "uspto_patents", json.dumps([_ev("patent_registry", None, "t3")]),
         "2026-12-02", json.dumps({"date_basis": "filing_date"}), "sig-t3", "old"),
        ("n1", "nih_reporter", json.dumps([_ev("nih_reporter", None, "n1")]),
         None, "{}", "sig-n1", "old"),
        ("other1", "unrelated_source", json.dumps([_ev("unrelated_source", "20261205", "o1")]),
         None, "{}", "sig-o1", "old"),
        ("badjson", "openfda_maude", "{broken", None, "{}", "sig-bad", "old"),
        ("nonlist", "openfda_maude", json.dumps({"published_at": "20261005"}), None, "{}", "sig-nonlist", "old"),
        ("empty", "openfda_maude", "[]", None, "{}", "sig-empty", "old"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def _rows(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    out = {row["event_id"]: dict(row) for row in con.execute("SELECT * FROM intel_event")}
    con.close()
    return out


def test_dry_run_projects_exact_three_rule_changes_and_stays_read_only(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = db.read_bytes()
    r = bf.run(db)
    assert db.read_bytes() == before and r["mode"] == "dry-run"
    assert (r["scanned_events"], r["changed_events"], r["changed_items"]) == (15, 3, 4)
    assert r["by_rule"] == {"maude_compact_to_iso": 2, "procurement_snapshot_to_fpds": 1,
                            "patent_missing_grant_date": 1}
    assert (r["invalid_json_events"], r["nonlist_evidence_events"]) == (1, 1)
    assert r["already_iso_maude_items"] == 1 and r["already_aligned_procurement_items"] == 1
    assert r["already_dated_patent_items"] == 1
    assert r["skipped_unrecognized_maude_items"] == 1
    assert r["skipped_procurement_missing_source_items"] == 1
    assert r["skipped_procurement_basis_mismatch_items"] == 1
    assert r["skipped_patent_missing_or_unconfirmed_grant_items"] == 1
    assert (r["events_missing_published_at_before"], r["events_missing_published_at_after_projected"]) == (3, 2)
    assert (r["missing_published_at_items_before"], r["missing_published_at_items_after_projected"]) == (3, 2)
    assert (r["events_with_non_iso_published_at_before"], r["events_with_non_iso_published_at_after_projected"]) == (3, 2)
    assert (r["non_iso_published_at_items_before"], r["non_iso_published_at_items_after_projected"]) == (4, 2)
    assert (r["dated_complete_events_before"], r["dated_complete_events_after_projected"]) == (9, 10)
    assert (r["procurement_exact_mismatch_events_before"], r["procurement_exact_mismatch_events_after_projected"]) == (2, 1)
    assert (r["procurement_date_mismatch_events_before"], r["procurement_date_mismatch_events_after_projected"]) == (2, 1)
    assert [s["event_id"] for s in r["sample_changes"]] == ["m1", "p1", "t1"]


def test_apply_backs_up_first_changes_only_target_rows_and_is_idempotent(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    old = _rows(db)
    with pytest.raises(ValueError):
        bf.run(db, apply=True)
    existing = tmp_path / "exists.db"
    existing.write_bytes(b"x")
    with pytest.raises(FileExistsError):
        bf.run(db, apply=True, backup=existing)
    backup = tmp_path / "before.db"
    r = bf.run(db, apply=True, backup=backup)
    assert backup.is_file() and r["changed_events"] == 3 and r["changed_items"] == 4
    assert r["content_signatures_cleared_for_resign"] == 3 and r["apply_timestamp_utc"]
    assert r["backup_quick_check"] == "ok" and r["backup_path"] == str(backup.resolve())
    assert r["second_pass_changed_events"] == r["second_pass_changed_items"] == 0
    assert r["idempotent"] is True
    assert _rows(backup) == old
    new = _rows(db)

    m1 = json.loads(new["m1"]["evidence_json"])
    assert [x["published_at"] for x in m1] == ["2026-10-05", "2026-11-30"]
    assert [x["quote"] for x in m1] == ["stored quote", "stored quote"]
    p1 = json.loads(new["p1"]["evidence_json"])
    assert p1[0]["published_at"] == "2026-10-20T07:51:41Z"
    t1 = json.loads(new["t1"]["evidence_json"])
    assert t1[0]["published_at"] == "2026-12-02"
    for eid in ("m1", "p1", "t1"):
        assert new[eid]["content_signature"] is None and new[eid]["updated_at"] != "old"
        for field in ("source_id", "source_published_at", "extra_json"):
            assert new[eid][field] == old[eid][field]
    for eid in ("m2", "m3", "p2", "p3", "p4", "t2", "t3", "n1", "other1", "badjson", "nonlist", "empty"):
        assert new[eid] == old[eid]

    after_first = db.read_bytes()
    again = bf.run(db)
    assert again["mode"] == "dry-run" and again["changed_events"] == 0 and again["changed_items"] == 0
    assert again["by_rule"] == {}
    assert again["already_iso_maude_items"] == 3 and again["already_aligned_procurement_items"] == 2
    assert again["already_dated_patent_items"] == 2
    assert (again["events_missing_published_at_before"], again["events_missing_published_at_after_projected"]) == (2, 2)
    assert (again["events_with_non_iso_published_at_before"], again["events_with_non_iso_published_at_after_projected"]) == (2, 2)
    assert again["procurement_exact_mismatch_events_before"] == 1

    backup2 = tmp_path / "before2.db"
    second = bf.run(db, apply=True, backup=backup2)
    assert second["changed_events"] == 0 and second["content_signatures_cleared_for_resign"] == 0
    assert db.read_bytes() == after_first and _rows(backup2) == new
    assert existing.read_bytes() == b"x"


def test_cli_json_reports_dry_run_and_apply_requires_backup(tmp_path, capsys):
    db = tmp_path / "radar.db"
    _fixture(db)
    assert bf.main(["--db", str(db), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "dry-run" and payload["changed_events"] == 3
    with pytest.raises(SystemExit):
        bf.main(["--db", str(db), "--apply"])
    with pytest.raises(SystemExit):
        bf.main(["--db", str(db), "--backup", str(tmp_path / "unused.sqlite")])
    assert not (tmp_path / "unused.sqlite").exists()


def test_failed_backup_integrity_check_blocks_apply_and_preserves_database(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = db.read_bytes()
    backup = tmp_path / "before.db"
    monkeypatch.setattr(bf, "_sqlite_quick_check", lambda _path: "*** in database main ***")
    with pytest.raises(RuntimeError, match="backup quick_check failed"):
        bf.run(db, apply=True, backup=backup)
    assert backup.is_file(), "raw backup stays available for inspection"
    assert db.read_bytes() == before, "no evidence/signature/timestamp may change"
