"""Read-only structural evidence audit exposes missing dates/quotes without guessing."""
from __future__ import annotations

import json
import sqlite3

from tools.ops import event_evidence_audit as ea


def _evidence(**overrides):
    item = {
        "url": "https://example.test/record/1",
        "source_type": "registry",
        "published_at": "2026-12-01",
        "quote": "Official record quote",
        "location": "row 1",
        "retrieved_at": "2026-12-30T00:00:00+00:00",
    }
    item.update(overrides)
    return item


def _fixture(path):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE intel_event(event_id TEXT, source_id TEXT, event_type TEXT, evidence_json TEXT)")
    rows = [
        ("e1", "good", "patent", json.dumps([_evidence(), _evidence(url="https://example.test/record/2")])),
        ("e2", "good", "patent", json.dumps([_evidence(published_at=None)])),
        ("e3", "bad", "other", "{broken"),
        ("e4", "bad", "other", json.dumps({"url": "https://example.test/not-a-list"})),
        ("e5", "bad", "other", "[]"),
        ("e6", "bad", "other", json.dumps([_evidence(), "not-a-dict"])),
        ("e7", "urlbad", "other", json.dumps([_evidence(url="ftp://example.test/record")])),
        ("e8", "good", "patent", json.dumps([_evidence(), _evidence(url="https://example.test/record/2", quote="", location=None)])),
        ("e9", "compact", "other", json.dumps([_evidence(published_at="20261205")])),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?)", rows)
    con.commit()
    con.close()


def test_audit_reports_core_temporal_and_structural_defects_read_only(tmp_path):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = db.read_bytes()
    report = ea.audit(db, sample_limit=20)
    assert db.read_bytes() == before and report["read_only"] is True
    t = report["totals"]
    assert t["scanned_events"] == 9 and t["evidence_items"] == 9 and t["dict_items"] == 8 and t["non_dict_items"] == 1
    assert (t["invalid_json_events"], t["nonlist_events"], t["empty_evidence_events"]) == (1, 1, 1)
    assert t["events_with_non_dict_items"] == 1 and t["events_with_invalid_url"] == 1
    # Core-complete: e1 and e2 (e2 lacks only the separately reported temporal field).
    assert t["core_complete_events"] == 3 and t["core_incomplete_events"] == 6
    assert t["core_complete_pct"] == 33.33
    assert t["core_missing_items_by_field"] == {"location": 1, "quote": 1}
    assert t["core_missing_events_by_field"] == {"location": 1, "quote": 1}
    # Temporal completeness is separate: e1/e6/e7/e8 have every dict evidence item dated;
    # e2 is the only parsed list with a missing published_at (e3/e4/e5 have no parsed items).
    assert t["dated_complete_events"] == 5 and t["events_missing_published_at"] == 1
    assert t["published_at_missing_items"] == 1 and t["dated_complete_pct"] == 55.56
    assert t["events_with_non_iso_published_at"] == 1 and t["non_iso_published_at_items"] == 1
    assert t["evidence_items"] == t["dict_items"] + t["non_dict_items"]
    assert report["by_source"]["good"]["events"] == 3
    assert report["by_source"]["good"]["core_complete_events"] == 2
    assert report["by_source"]["bad"]["invalid_json_events"] == 1
    assert report["by_source"]["bad"]["nonlist_events"] == 1
    assert report["by_source"]["bad"]["empty_evidence_events"] == 1
    assert report["by_source"]["urlbad"]["events_with_invalid_url"] == 1
    assert report["by_source"]["compact"]["events_with_non_iso_published_at"] == 1
    assert report["by_source"]["compact"]["non_iso_published_at_items"] == 1
    assert report["by_source"]["compact"]["dated_complete_events"] == 1
    assert report["schema"] == "medradar.phase3.event_evidence_audit.v0_2"
    reasons = {(s["event_id"], s["reason"]) for s in report["samples"]}
    assert ("e2", "missing_published_at") in reasons
    assert ("e3", "invalid_json") in reasons
    assert ("e6", "non_dict_item") in reasons
    assert ("e7", "invalid_url") in reasons
    assert ("e9", "non_iso_published_at") in reasons
    assert any(eid == "e8" and reason == "missing_core_fields" for eid, reason in reasons)
    assert report["network_reachability_checked"] is False


def test_cli_json_and_out_write_report_only(tmp_path, capsys):
    db = tmp_path / "radar.db"
    _fixture(db)
    before = db.read_bytes()
    out = tmp_path / "evidence_audit.json"
    assert ea.main(["--db", str(db), "--json", "--out", str(out), "--sample-limit", "3"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["totals"]["scanned_events"] == 9 and db.read_bytes() == before
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved["totals"] == payload["totals"] and len(saved["samples"]) == 3
    assert ea.main(["--db", str(db), "--out", str(tmp_path / "report2.json")]) == 0
    assert db.read_bytes() == before
