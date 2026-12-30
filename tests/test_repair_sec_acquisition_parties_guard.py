"""Guarded historical SEC acquisition party repair: plan, apply, rollback, headroom."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from types import SimpleNamespace

import pytest

from tools.ops import repair_sec_acquisition_parties as repair

LONGVIEW = "completed a business combination on February 12, 2021, pursuant to which Longview acquired Butterfly Network, Inc."
QORVO = ('("SMP"), a Florida corporation, and on October 4, 2023, Zomedica Inc. acquired all of the outstanding '
         'membership interests of Qorvo Biotechnologies, LLC ("QBT"), a Delaware limited liability company.')
NOISE = ("The Company recognized $ 1.8 million in revenues and $ 0.5 million in earnings in its consolidated income "
         "statement for the year ended December 31, 2024 from the activities of the acquired entities since the "
         "acquisition date of October 1, 2024.")
CAT = "On April 20, 2026, the Company acquired all the remaining outstanding shares of CathWorks Ltd."


def _entity(name: str, role: str, raw: str | None = None) -> dict:
    return {"name": name, "role": role, "raw": name if raw is None else raw, "identifier": None, "resolved_by": "verbatim"}


def _evidence(quote: str) -> str:
    return json.dumps([{"url": "https://example.invalid/filing.htm", "source_type": "sec_10k",
                        "published_at": "2026-03-16", "quote": quote, "location": "paragraph 1"}])


def _db(path):
    con = sqlite3.connect(str(path))
    con.execute("""CREATE TABLE intel_event (
        event_id TEXT PRIMARY KEY, event_type TEXT, status TEXT, title TEXT, summary TEXT,
        event_date TEXT, event_date_precision TEXT, confidence REAL, importance REAL, source_id TEXT,
        entities_json TEXT, evidence_json TEXT, source_published_at TEXT, updated_at TEXT)""")
    rows = [
        ("ev_longview", "acquisition", "completed", "pursuant 收购 Butterfly Network", LONGVIEW,
         "2021-02-12", "day", 0.6, 0.55, "sec_edgar",
         json.dumps([_entity("pursuant", "acquirer"), _entity("Butterfly Network", "target")], ensure_ascii=False),
         _evidence(LONGVIEW), "2026-02-27", "2026-12-06T06:58:56+00:00"),
        ("ev_qorvo", "acquisition", "completed", "Zomedica Inc 收购 all", QORVO,
         "2023-10-04", "day", 0.65, 0.55, "sec_edgar",
         json.dumps([_entity("Zomedica Inc", "acquirer"),
                     _entity("all", "target", "all of the outstanding membership interests of Qorvo Biotechnologies")],
                    ensure_ascii=False),
         _evidence(QORVO), "2026-03-16", "2026-12-18T08:37:32+00:00"),
        ("ev_noise", "acquisition", "completed", "from the activities 收购 entities since the acquisition date", NOISE,
         "2024-12-31", "day", 0.6, 0.55, "sec_edgar",
         json.dumps([_entity("from the activities", "acquirer"),
                     _entity("entities since the acquisition date", "target",
                             "entities since the acquisition date of October 1")], ensure_ascii=False),
         _evidence(NOISE), "2026-02-27", "2026-12-06T06:58:56+00:00"),
        ("ev_consistent", "acquisition", "completed", "Medtronic 收购 CathWorks Ltd", CAT,
         "2026-04-20", "day", 0.8, 0.55, "sec_edgar",
         json.dumps([_entity("Medtronic", "acquirer"),
                     _entity("CathWorks Ltd", "target", "all the remaining outstanding shares of CathWorks Ltd")],
                    ensure_ascii=False),
         _evidence(CAT), "2026-12-02", "2026-12-30T04:44:27+00:00"),
    ]
    con.executemany("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    con.commit()
    con.close()


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path):
    con = sqlite3.connect(str(path))
    con.row_factory = sqlite3.Row
    try:
        return {row["event_id"]: dict(row) for row in con.execute("SELECT * FROM intel_event")}
    finally:
        con.close()


def test_duplicate_regex_matches_collapse_but_distinct_parties_stay_ambiguous():
    entities = [SimpleNamespace(role="acquirer", name="X", raw="X"), SimpleNamespace(role="target", name="Y", raw="Y")]
    a = SimpleNamespace(event_date="2025-01-01", status="completed", title="X 完成收购 Y", entities=entities)
    b = SimpleNamespace(event_date="2025-01-01", status="completed", title="X 收购 Y", entities=entities)
    state, chosen = repair._replayed_event([a, b], b.title)
    assert state == "one" and chosen is b
    other_entities = [entities[0], SimpleNamespace(role="target", name="Z", raw="Z")]
    c = SimpleNamespace(event_date="2025-01-01", status="completed", title="X 收购 Z", entities=other_entities)
    assert repair._replayed_event([a, c], a.title) == ("ambiguous", None)


def test_dry_run_finds_only_two_grounded_repairs_and_lists_noise_for_review(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    before = _sha(db)
    result = repair.run(db)
    assert result["mode"] == "dry-run" and result["db_written"] is False and result["backup_path"] is None
    assert result["scanned"] == 4 and result["candidates"] == 2
    assert result["excluded"]["already_consistent"] == 1
    assert result["excluded"]["no_current_extraction"] == 1
    assert [item["event_id"] for item in result["changes"]] == ["ev_longview", "ev_qorvo"]
    assert [item["event_id"] for item in result["follow_up_no_current_extraction"]] == ["ev_noise"]
    changes = {item["event_id"]: item for item in result["changes"]}
    assert changes["ev_longview"]["title_after"] == "Longview 收购 Butterfly Network"
    assert [(e["role"], e["name"]) for e in changes["ev_longview"]["new_entities"]] == [
        ("acquirer", "Longview"), ("target", "Butterfly Network")]
    assert changes["ev_qorvo"]["title_after"] == "Zomedica Inc 收购 Qorvo Biotechnologies"
    assert [(e["role"], e["name"]) for e in changes["ev_qorvo"]["new_entities"]] == [
        ("acquirer", "Zomedica Inc"), ("target", "Qorvo Biotechnologies")]
    assert _sha(db) == before
    assert not (tmp_path / "backup.db").exists()


def test_changed_target_grounded_while_unchanged_normalized_filer_anchor_is_not_required_verbatim(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    quote = ('Acquisition On April 17, 2026, the Company acquired the issued share capital of '
             'LEX Diagnostics Limited ("LEX Diagnostics"), a privately held molecular diagnostics company.')
    con = sqlite3.connect(str(db))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        "ev_quidel", "acquisition", "completed", "QuidelOrtho 收购 the issued share capital", quote,
        "2026-04-17", "day", 0.8, 0.55, "sec_edgar",
        json.dumps([_entity("QuidelOrtho", "acquirer"),
                    _entity("the issued share capital", "target", "the issued share capital of LEX Diagnostics Limited")],
                   ensure_ascii=False),
        _evidence(quote), "2026-05-01", "2026-12-06T06:58:56+00:00",
    ))
    con.commit()
    con.close()
    result = repair.run(db)
    assert result["candidates"] == 3 and result["excluded"]["ungrounded_party"] == 0
    change = next(item for item in result["changes"] if item["event_id"] == "ev_quidel")
    assert change["title_after"] == "QuidelOrtho 收购 LEX Diagnostics Limited"
    assert ("QuidelOrtho" not in quote) and ("LEX Diagnostics Limited" in quote)
    assert [(item["role"], item["name"]) for item in change["new_entities"]] == [
        ("acquirer", "QuidelOrtho"), ("target", "LEX Diagnostics Limited")]


def test_zero_width_formatting_does_not_reject_grounded_rights_target(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    quote = ("Through the acquisition of QBT on October 4, 2023, Zomedica acquired all rights to the "
             "TRUFORMA product line for both human and animal applications.")
    summary = "\u200b We market diagnostic products for: \u200b - TSH \u200b " + quote
    con = sqlite3.connect(str(db))
    con.execute("INSERT INTO intel_event VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        "ev_zomedica_rights", "acquisition", "completed", "Zomedica 收购 all rights", summary,
        "2023-10-04", "day", 0.8, 0.55, "sec_edgar",
        json.dumps([_entity("Zomedica", "acquirer"),
                    _entity("all rights", "target", "all rights to the TRUFORMA product line for both human and animal applications")],
                   ensure_ascii=False),
        _evidence(quote), "2026-03-16", "2026-12-06T06:58:56+00:00",
    ))
    con.commit()
    con.close()
    result = repair.run(db)
    assert result["candidates"] == 3 and result["excluded"]["evidence_mismatch"] == 0
    change = next(item for item in result["changes"] if item["event_id"] == "ev_zomedica_rights")
    assert change["title_after"] == "Zomedica 收购 TRUFORMA product line"
    assert [(item["role"], item["name"]) for item in change["new_entities"]] == [
        ("acquirer", "Zomedica"), ("target", "TRUFORMA product line")]
    assert "\u200b" in summary and "\u200b" not in quote


def test_apply_updates_only_title_entities_timestamp_with_backup_and_is_idempotent(tmp_path):
    db = tmp_path / "radar.db"
    _db(db)
    original = _rows(db)
    backup = tmp_path / "backups" / "radar.before-sec-party-repair.db"
    result = repair.run(db, apply=True, backup=backup)
    assert result["updated_rows"] == 2 and result["db_written"] is True
    assert result["backup_quick_check"] == "ok" and result["db_quick_check"] == "ok"
    assert result["backup_path"] == str(backup.resolve())
    assert result["remaining_candidates"] == 0 and result["idempotent"] is True
    assert backup.is_file() and _sha(backup) != _sha(db)
    after = _rows(db)
    for event_id in ("ev_longview", "ev_qorvo"):
        protected = set(original[event_id]) - {"title", "entities_json", "updated_at"}
        assert {key: after[event_id][key] for key in protected} == {key: original[event_id][key] for key in protected}
        assert after[event_id]["updated_at"] != original[event_id]["updated_at"]
    for event_id in ("ev_noise", "ev_consistent"):
        assert after[event_id] == original[event_id]
    assert after["ev_longview"]["title"] == "Longview 收购 Butterfly Network"
    assert after["ev_qorvo"]["title"] == "Zomedica Inc 收购 Qorvo Biotechnologies"
    stored = json.loads(after["ev_qorvo"]["entities_json"])
    assert stored[1]["name"] == "Qorvo Biotechnologies"
    assert stored[1]["raw"] == "all of the outstanding membership interests of Qorvo Biotechnologies"
    assert stored[1]["resolved_by"] == "verbatim"

    second_backup = tmp_path / "backups" / "second-must-not-exist.db"
    again = repair.run(db, apply=True, backup=second_backup)
    assert again["updated_rows"] == 0 and again["db_written"] is False
    assert again["backup_path"] is None and again["idempotent"] is True
    assert not second_backup.exists()
    with pytest.raises(FileExistsError):
        repair.run(db, apply=True, backup=backup)
    with pytest.raises(ValueError, match="--backup requires --apply"):
        repair.run(db, backup=tmp_path / "not-used.db")


def test_low_disk_refuses_apply_before_creating_directory_while_dry_run_still_reports(tmp_path, monkeypatch):
    db = tmp_path / "radar.db"
    _db(db)
    before = _sha(db)
    estimate = db.stat().st_size
    available = estimate + repair.MIN_FREE_RESERVE_BYTES - 1
    monkeypatch.setattr(repair.shutil, "disk_usage", lambda _path: SimpleNamespace(free=available))
    dry = repair.run(db)
    assert dry["candidates"] == 2 and dry["db_written"] is False
    space = dry["space_preflight"]
    assert space["estimated_backup_bytes"] == estimate
    assert space["required_free_bytes"] == estimate + repair.MIN_FREE_RESERVE_BYTES
    assert space["available_bytes"] == available and space["sufficient"] is False
    backup = tmp_path / "new-parent" / "backup.db"
    with pytest.raises(RuntimeError, match="insufficient free space for complete backup plus reserve"):
        repair.run(db, apply=True, backup=backup)
    assert not backup.parent.exists()
    assert _sha(db) == before
