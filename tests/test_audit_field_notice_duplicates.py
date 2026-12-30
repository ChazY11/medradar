"""Read-only duplicate field-notice audit, including raw vs logical latency sensitivity."""
from __future__ import annotations

import json
import sqlite3

from medradar.intelligence.events.store import EventStore
from tools.ops import audit_field_notice_duplicates as audit_tool


def _insert(db, event_id, source, published, detected, notice_id="", canonical=None, phase="live"):
    extra = {"notice_id": notice_id} if notice_id else {}
    con = sqlite3.connect(str(db))
    try:
        con.execute(
            "INSERT INTO intel_event(event_id,event_type,status,title,source_published_at,"
            "first_detected_at,discovery_phase,source_id,entities_json,evidence_json,extra_json,"
            "updated_at,canonical_event_id) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (event_id, "safety_event", "announced", f"Notice {notice_id or event_id}", published,
             detected, phase, source, "[]", "[]", json.dumps(extra), detected, canonical))
        con.commit()
    finally:
        con.close()


def _fixture(tmp_path):
    db = tmp_path / "radar.db"
    with EventStore(db):
        pass
    # Duplicate hit: two raw rows, same official notice and same first sighting.
    _insert(db, "ev_dup_hit_a", "bfarm_fsn", "2026-12-01T00:00:00+00:00", "2026-12-01T10:00:00+00:00", "A-1")
    _insert(db, "ev_dup_hit_b", "bfarm_fsn", "2026-12-01T00:00:00+00:00", "2026-12-01T10:00:00+00:00", "A-1", "cev_a")
    # Duplicate miss: neither legacy row has a canonical link.
    _insert(db, "ev_dup_miss_a", "fda_device_alerts", "2026-12-01T00:00:00+00:00", "2026-12-02T12:00:00+00:00", "B-1")
    _insert(db, "ev_dup_miss_b", "fda_device_alerts", "2026-12-01T00:00:00+00:00", "2026-12-02T12:00:00+00:00", "B-1")
    # Unique rows (one with notice_id, one without) remain in the logical denominator.
    _insert(db, "ev_unique_hit", "mhra_fsn", "2026-12-01T00:00:00+00:00", "2026-12-01T02:00:00+00:00", "C-1")
    _insert(db, "ev_unique_miss", "fda_device_alerts", "2026-12-01T00:00:00+00:00", "2026-12-02T12:00:00+00:00")
    return db


def test_duplicate_groups_and_logical_latency_sensitivity_are_exact_and_read_only(tmp_path):
    db = _fixture(tmp_path)
    before = db.read_bytes()
    result = audit_tool.audit(db)
    assert db.read_bytes() == before
    assert result["mode"] == "read-only" and result["db_written"] is False
    assert result["intel_event_rows"] == 6 and result["rows_with_notice_id"] == 5
    assert result["unique_notice_keys"] == 3 and result["duplicate_groups"] == 2 and result["extra_rows"] == 2
    assert result["by_source"] == {"bfarm_fsn": 1, "fda_device_alerts": 1}
    assert result["groups_without_any_canonical_link"] == 1 and result["groups_with_some_canonical_link"] == 1
    raw = result["latency_raw_official"]
    logical = result["latency_logical_notice"]
    assert raw["live"] == 6 and raw["within_24h"] == 3 and raw["over_24h"] == 3 and raw["matches_latency_summary"] is True
    assert logical["live"] == 4 and logical["within_24h"] == 2 and logical["over_24h"] == 2
    assert logical["hits_needed_for_95_percent"] == 4 and logical["additional_hits_needed"] == 2
    assert logical["target_95_met"] is False
    assert result["removed_by_logical_dedupe"] == {"live_rows": 2, "within_24h_rows": 1, "over_24h_rows": 1}
    first = result["groups"][0]
    assert first["source_id"] == "bfarm_fsn" and first["notice_id"] == "A-1"
    assert first["representative_event_id"] == "ev_dup_hit_a"
    assert first["event_ids"] == ["ev_dup_hit_a", "ev_dup_hit_b"]
    assert first["canonical_event_ids"] == [None, "cev_a"]
    assert all(not group["different_first_detected_at"] for group in result["groups"])


def test_cli_json_reports_same_metrics_without_write_option(tmp_path, capsys):
    db = _fixture(tmp_path)
    assert audit_tool.main(["--db", str(db), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["duplicate_groups"] == 2 and payload["db_written"] is False
    assert payload["latency_raw_official"]["live"] == 6
    assert payload["latency_logical_notice"]["live"] == 4


def test_unique_rows_mean_no_duplicates_and_same_raw_logical_view(tmp_path):
    db = tmp_path / "radar.db"
    with EventStore(db):
        pass
    _insert(db, "ev_only", "mhra_fsn", "2026-12-01T00:00:00+00:00", "2026-12-01T02:00:00+00:00", "C-1")
    result = audit_tool.audit(db)
    assert result["duplicate_groups"] == 0 and result["groups"] == []
    assert result["latency_raw_official"]["live"] == result["latency_logical_notice"]["live"] == 1
    assert result["removed_by_logical_dedupe"] == {"live_rows": 0, "within_24h_rows": 0, "over_24h_rows": 0}
