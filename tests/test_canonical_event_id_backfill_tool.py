"""Safety contract for the canonical-id-only historical backfill tool."""
from __future__ import annotations

import json
import sqlite3

import pytest

from medradar.intelligence.events.schema import canonical_event_id
from tools.ops.backfill_canonical_event_ids import main


def _fixture(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, extra_json TEXT, canonical_event_id TEXT)")
    rows = [
        ("ev_cn_old", {"announcement_id": "1225713475"}, None),
        ("ev_cn_new", {"announcement_id": "1225713475"}, ""),
        ("ev_nih", {"project_num": "1UG3NS150067-01"}, None),
        ("ev_media", {"headline": "no official id"}, None),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?)", [(e, json.dumps(x), c) for e, x, c in rows])
    con.commit()
    con.close()


def _rows(path):
    con = sqlite3.connect(path)
    try:
        return dict(con.execute("SELECT event_id, canonical_event_id FROM intel_event"))
    finally:
        con.close()


def test_default_is_read_only_plan_and_writes_report(tmp_path, capsys):
    db = tmp_path / "radar.db"
    report = tmp_path / "plan.json"
    _fixture(db)
    before = _rows(db)
    assert main(["--store", str(db), "--report", str(report)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["mode"] == "dry_run" and data["applied"] is False and data["updates"] == 3
    assert data["canonical_groups"] == 2 and data["duplicate_groups"] == 1 and data["duplicate_excess_rows"] == 1
    assert data["backup_path"] is None
    assert _rows(db) == before
    assert json.loads(report.read_text(encoding="utf-8")) == data
    assert not (tmp_path / "before.sqlite").exists()


def test_apply_requires_new_backup_path(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = _rows(db)
    with pytest.raises(SystemExit):
        main(["--store", str(db), "--apply"])
    assert _rows(db) == before
    with pytest.raises(SystemExit):
        main(["--store", str(db), "--backup", str(tmp_path / "unused.sqlite")])
    assert _rows(db) == before


def test_apply_backs_up_then_updates_only_canonical_and_is_idempotent(tmp_path, capsys):
    db = tmp_path / "radar.db"
    backup = tmp_path / "before-canonical.sqlite"
    _fixture(db)
    before = _rows(db)
    assert main(["--store", str(db), "--apply", "--backup", str(backup)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["mode"] == "apply" and data["applied"] is True
    assert data["updated_rows"] == 3 and data["second_pass_updates"] == 0 and data["idempotent"] is True
    assert data["backup_quick_check"] == "ok" and data["backup_path"] == str(backup)
    assert data["duplicate_groups"] == 1 and data["duplicate_excess_rows"] == 1
    assert backup.exists() and _rows(backup) == before
    after = _rows(db)
    ann = canonical_event_id({"announcement_id": "1225713475"})
    assert after["ev_cn_old"] == after["ev_cn_new"] == ann
    assert after["ev_nih"] == canonical_event_id({"project_num": "1UG3NS150067-01"})
    assert after["ev_media"] is None
    assert set(after) == set(before), "backfill must never delete or merge events"

    second_backup = tmp_path / "before-second.json.sqlite"
    assert main(["--store", str(db), "--apply", "--backup", str(second_backup)]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["updated_rows"] == 0 and second["second_pass_updates"] == 0 and second["idempotent"] is True
    assert _rows(db) == after


def test_apply_adds_missing_column_after_backup_and_second_run_is_noop(tmp_path, capsys):
    db = tmp_path / "legacy.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE intel_event(event_id TEXT PRIMARY KEY, extra_json TEXT)")
    con.execute("INSERT INTO intel_event VALUES(?,?)", ("ev_old", json.dumps({"notice_id": "41796131"})))
    con.commit()
    con.close()
    backup = tmp_path / "before-add-column.sqlite"
    assert main(["--store", str(db), "--apply", "--backup", str(backup)]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["added_canonical_column"] is True and data["updated_rows"] == 1 and data["idempotent"] is True
    backup_cols = {r[1] for r in sqlite3.connect(backup).execute("PRAGMA table_info(intel_event)")}
    assert "canonical_event_id" not in backup_cols
    value = sqlite3.connect(db).execute("SELECT canonical_event_id FROM intel_event WHERE event_id='ev_old'").fetchone()[0]
    assert value == canonical_event_id({"notice_id": "41796131"})
    assert main(["--store", str(db)]) == 0
    second = json.loads(capsys.readouterr().out)
    assert second["updates"] == 0
