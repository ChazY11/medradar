from __future__ import annotations

import json
import sqlite3
from datetime import date
from pathlib import Path

from tools.ops.repair_future_watermarks import apply_repairs, plan_repairs


def _db(tmp_path: Path):
    path = tmp_path / "radar.db"
    connection = sqlite3.connect(path)
    connection.execute(
        "CREATE TABLE source_state (source_id TEXT PRIMARY KEY, watermark TEXT, updated_at TEXT)")
    connection.executemany(
        "INSERT INTO source_state(source_id, watermark, updated_at) VALUES (?,?,?)",
        [("openfda_recall", "2027-01-09", "t0"), ("crossref", "2026-12-18", "t0"),
         ("past", "2026-01-01", "t0"), ("none", None, "t0")])
    connection.commit()
    connection.close()
    return path


def test_plan_only_flags_watermarks_beyond_the_one_day_grace(tmp_path: Path):
    db = _db(tmp_path)
    repairs = plan_repairs(str(db), today=date(2026, 12, 17))
    assert repairs == [{"source_id": "openfda_recall", "old": "2027-01-09", "new": "2026-12-18"}]
    # dry run leaves the database untouched
    assert plan_repairs(str(db), today=date(2026, 12, 17)) == repairs


def test_apply_updates_with_rollback_record(tmp_path: Path):
    db = _db(tmp_path)
    repairs = plan_repairs(str(db), today=date(2026, 12, 17))
    audit = tmp_path / "audit.json"
    results = apply_repairs(str(db), repairs, audit_path=audit)
    assert results[0]["status"] == "updated"
    record = json.loads(audit.read_text(encoding="utf-8"))
    assert record["repairs"][0]["old"] == "2027-01-09"
    connection = sqlite3.connect(db)
    values = dict(connection.execute("SELECT source_id, watermark FROM source_state").fetchall())
    connection.close()
    assert values["openfda_recall"] == "2026-12-18"
    assert values["crossref"] == "2026-12-18" and values["past"] == "2026-01-01"
    assert plan_repairs(str(db), today=date(2026, 12, 17)) == []
