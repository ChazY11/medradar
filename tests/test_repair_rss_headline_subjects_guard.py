"""Round116: historical media-subject repair is narrow, backed up and idempotent."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from types import SimpleNamespace

import pytest

from tools.ops import repair_rss_headline_subjects as repair


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _row(i, old, title=None, *, source="news_prnews_health", evidence_quote=None, confidence=0.30, status="unknown"):
    title = title or old
    quote = evidence_quote if evidence_quote is not None else title
    return (
        i, source, "product_launch", title,
        json.dumps([{"name": old, "role": "subject", "raw": old, "identifier": None, "resolved_by": "verbatim"}]),
        json.dumps([{"url": f"https://example.invalid/{i}", "quote": quote, "source_type": "media_rss"}]),
        "{}", confidence, status, "2026-12-28T00:00:00+00:00",
    )


def _db(path):
    con = sqlite3.connect(path)
    con.execute("""
        CREATE TABLE intel_event(
            event_id TEXT PRIMARY KEY, source_id TEXT, event_type TEXT, title TEXT,
            entities_json TEXT, evidence_json TEXT, extra_json TEXT,
            confidence REAL, status TEXT, updated_at TEXT)
    """)
    rows = [
        _row("ev_evs", "EVS Launches AssureFaceMatch", "EVS Launches AssureFaceMatch to Prevent Account Takeover"),
        _row("ev_adv", "Advanced MedAesthetic Partners Signs", "Advanced MedAesthetic Partners Signs Ignite Partnership with Heyday"),
        _row("ev_prov", "Provident Healthcare Partners Advises", "Provident Healthcare Partners Advises Solomon Family Dentistry"),
        _row("ev_asy", "Asymchem Successfully Completes Its", "Asymchem Successfully Completes Its First EMA-Coordinated Inspection"),
        # Controls that must not change.
        _row("ev_clean", "New England Biolabs", "New England Biolabs® launches Monarch dsRNA Removal Kit"),
        _row("ev_composite", "SomnoMed Announces Global Commercial", "J&J launches Monarch robotic surgery platform"),
        _row("ev_official", "Viatris Receives FDA Approval of KLADGLO", confidence=0.80, status="completed"),
        _row("ev_other_feed", "Mabwell Receives NMPA Approval", source="news_medtechdive"),
        _row("ev_bad_evidence", "GRAIL Launches Underwritten Offering", evidence_quote="unrelated article"),
        _row("ev_partners_verb", "Acme Partners with Beta", "Acme Partners with Beta on a Connected Device"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def test_dry_run_lists_only_clear_legacy_fragments_and_never_writes(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    before = _sha(db)
    result = repair.run(db)
    assert _sha(db) == before
    assert result["mode"] == "dry-run" and result["db_written"] is False and result["backup_path"] is None
    assert result["scanned"] == 9  # only PRNewswire rows are in scope
    assert result["candidates"] == 4
    pairs = {item["event_id"]: (item["old_subject"], item["new_subject"]) for item in result["changes"]}
    assert pairs == {
        "ev_evs": ("EVS Launches AssureFaceMatch", "EVS"),
        "ev_adv": ("Advanced MedAesthetic Partners Signs", "Advanced MedAesthetic Partners"),
        "ev_prov": ("Provident Healthcare Partners Advises", "Provident Healthcare Partners"),
        "ev_asy": ("Asymchem Successfully Completes Its", "Asymchem"),
    }
    with pytest.raises(ValueError, match="requires a new --backup"):
        repair.run(db, apply=True)
    with pytest.raises(ValueError, match="--backup requires --apply"):
        repair.run(db, backup=tmp_path / "unused.db")
    assert _sha(db) == before


def test_apply_updates_only_subject_entities_with_backup_and_is_idempotent(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    con = sqlite3.connect(db)
    before_rows = {r[0]: r[1:] for r in con.execute("SELECT * FROM intel_event ORDER BY event_id")}
    con.close()
    backup = tmp_path / "backups" / "radar.before-rss-subject-repair.db"
    result = repair.run(db, apply=True, backup=backup)
    assert result["db_written"] is True and result["updated_rows"] == 4
    assert result["backup_quick_check"] == "ok" and result["db_quick_check"] == "ok"
    assert backup.exists() and backup.stat().st_size > 0
    assert result["remaining_candidates"] == 0 and result["idempotent"] is True

    con = sqlite3.connect(db)
    after_rows = {r[0]: r[1:] for r in con.execute("SELECT * FROM intel_event ORDER BY event_id")}
    con.close()
    expected = {"ev_evs": "EVS", "ev_adv": "Advanced MedAesthetic Partners",
                "ev_prov": "Provident Healthcare Partners", "ev_asy": "Asymchem"}
    for event_id, old_tuple in before_rows.items():
        new_tuple = after_rows[event_id]
        # source,type,title,evidence,extra,confidence,status unchanged; only entities_json and updated_at may move.
        assert new_tuple[:3] == old_tuple[:3]
        assert new_tuple[4:8] == old_tuple[4:8]
        if event_id in expected:
            obj = json.loads(new_tuple[3])
            assert len(obj) == 1
            assert obj[0]["name"] == expected[event_id] == obj[0]["raw"]
            assert obj[0]["role"] == "subject" and obj[0]["resolved_by"] == "verbatim"
            assert obj[0]["identifier"] is None
            assert new_tuple[8] != old_tuple[8]
        else:
            assert new_tuple == old_tuple

    bcon = sqlite3.connect(backup)
    backup_rows = {r[0]: r[1:] for r in bcon.execute("SELECT * FROM intel_event ORDER BY event_id")}
    assert backup_rows == before_rows
    bcon.close()

    second_backup = tmp_path / "should-not-exist.db"
    second = repair.run(db, apply=True, backup=second_backup)
    assert second["db_written"] is False and second["updated_rows"] == 0 and second["idempotent"] is True
    assert not second_backup.exists()
    with pytest.raises(FileExistsError):
        repair.run(db, apply=True, backup=backup)


def test_low_disk_refuses_backup_before_creating_anything_while_dry_run_still_reports(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    _db(db)
    before = _sha(db)
    estimate = db.stat().st_size
    available = estimate + repair.MIN_FREE_RESERVE_BYTES - 1
    monkeypatch.setattr(repair.shutil, "disk_usage", lambda _path: SimpleNamespace(free=available))

    dry = repair.run(db)
    assert dry["mode"] == "dry-run" and dry["candidates"] == 4 and dry["db_written"] is False
    space = dry["space_preflight"]
    assert space["estimated_backup_bytes"] == estimate
    assert space["min_free_reserve_bytes"] == 2 * 1024 ** 3
    assert space["available_bytes"] == available
    assert space["required_free_bytes"] == estimate + repair.MIN_FREE_RESERVE_BYTES
    assert space["sufficient"] is False

    backup = tmp_path / "would-need-new-dir" / "backup.db"
    with pytest.raises(RuntimeError, match="insufficient free space for complete backup plus reserve"):
        repair.run(db, apply=True, backup=backup)
    assert not backup.exists()
    assert not backup.parent.exists()
    assert _sha(db) == before
