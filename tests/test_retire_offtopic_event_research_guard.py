"""Round111: historical off-topic dossiers are quarantined only with backup + explicit apply."""
from __future__ import annotations

import json
import sqlite3
from types import SimpleNamespace

import pytest

from tools.ops import retire_offtopic_event_research as tool


def _db(tmp_path):
    path = tmp_path / "radar.db"
    con = sqlite3.connect(path)
    con.executescript("""
    CREATE TABLE intel_event(event_id TEXT,source_id TEXT,event_type TEXT,title TEXT,summary TEXT);
    CREATE TABLE research_task(task_id TEXT,kind TEXT,subject TEXT,state TEXT,label TEXT,result TEXT,
      last_error TEXT,lease_owner TEXT,lease_until TEXT,updated_at TEXT);
    CREATE TABLE research_report(report_id TEXT,kind TEXT,subject TEXT,task_id TEXT);
    """)
    events = [
        ("ev_pharma", "ir_jnj", "product_launch",
         "Johnson & Johnson receives FDA approval for TALVEY plus DARZALEX FASPRO",
         "Phase 3 myeloma drug trial results; progression-free survival compared to standard of care"),
        ("ev_noise", "news_prnews_health", "product_launch",
         "Mutual of America Foundation Announces Winners of the 2026 Community Partnership Award", ""),
        ("ev_orphan", "news_prnews_health", "licensing",
         "Lifepro Expands Wellness Lineup With Lymphatic Drainage Drops", ""),
        ("ev_monarch", "ir_jnj", "product_launch",
         "Johnson & Johnson Launches MONARCH Platform for Urology",
         "Integrated flexible robotic platform for endourology; endoscopic and percutaneous access"),
        ("ev_contego", "news_prnews_health", "acquisition",
         "Medtronic completes acquisition of Contego Medical, expanding leadership in carotid therapies", ""),
        ("ev_recall", "openfda_recall", "safety_event", "Acme recalls a ventilator", ""),
    ]
    con.executemany("INSERT INTO intel_event VALUES(?,?,?,?,?)", events)
    tasks = [
        ("event_research:ev_pharma:live", "event_research", "ev_pharma", "DONE", "J&J drug", '{"report_id":"old"}', None, None, None, "old"),
        ("event_research:ev_noise:live", "event_research", "ev_noise", "DONE", "partnership award", '{"report_id":"old"}', None, None, None, "old"),
        ("event_research:ev_monarch:live", "event_research", "ev_monarch", "DONE", "MONARCH", '{"report_id":"keep"}', None, None, None, "old"),
        ("event_research:ev_contego:live", "event_research", "ev_contego", "DONE", "Contego", '{"report_id":"keep"}', None, None, None, "old"),
        ("event_research:ev_recall:live", "event_research", "ev_recall", "DONE", "recall", '{"report_id":"keep"}', None, None, None, "old"),
        ("device_research:K260821:live", "device_research", "K260821", "DONE", "device", '{"report_id":"keep"}', None, None, None, "old"),
    ]
    con.executemany("INSERT INTO research_task VALUES(?,?,?,?,?,?,?,?,?,?)", tasks)
    reports = [
        ("event:ev_pharma:1", "event", "ev_pharma", "event_research:ev_pharma:live"),
        ("event:ev_pharma:2", "event", "ev_pharma", None),
        ("event:ev_noise:1", "event", "ev_noise", "event_research:ev_noise:live"),
        ("event:ev_noise:2", "event", "ev_noise", None),
        ("event:ev_orphan:1", "event", "ev_orphan", None),
        ("event:ev_monarch:1", "event", "ev_monarch", "event_research:ev_monarch:live"),
        ("event:ev_contego:1", "event", "ev_contego", "event_research:ev_contego:live"),
        ("event:ev_recall:1", "event", "ev_recall", "event_research:ev_recall:live"),
        ("device:K260821:1", "device", "K260821", "device_research:K260821:live"),
        ("event:ev_monarch:1", "event", "ev_monarch", None),
    ]
    con.executemany("INSERT INTO research_report VALUES(?,?,?,?)", reports)
    con.commit()
    con.close()
    return path


def _counts(db):
    con = sqlite3.connect(db)
    try:
        return {
            "tasks": dict(con.execute("SELECT state,COUNT(*) FROM research_task GROUP BY state").fetchall()),
            "reports": con.execute("SELECT COUNT(*) FROM research_report").fetchone()[0],
            "remaining_subjects": [r[0] for r in con.execute("SELECT DISTINCT subject FROM research_report ORDER BY subject")],
            "task_rows": con.execute("SELECT task_id,state,result,last_error FROM research_task ORDER BY task_id").fetchall(),
        }
    finally:
        con.close()


def test_default_plan_is_read_only_and_counts_tasks_and_all_event_report_snapshots(tmp_path):
    db = _db(tmp_path)
    before = _counts(db)
    plan = tool.run(db)
    assert plan["mode"] == "dry-run" and plan["db_written"] is False
    assert plan["off_topic_events_detected"] == 3
    assert plan["pending_tasks"] == 2 and plan["reports_to_delete"] == 5
    assert plan["work_remaining"] is True
    assert {x["event_id"] for x in plan["off_topic_events"]} == {"ev_pharma", "ev_noise", "ev_orphan"}
    assert plan["reports_by_subject"] == {"ev_noise": 2, "ev_orphan": 1, "ev_pharma": 2}
    assert _counts(db) == before
    assert list(tmp_path.glob("*.db.bak")) == []


def test_apply_requires_new_backup_path(tmp_path):
    db = _db(tmp_path)
    before = _counts(db)
    with pytest.raises(ValueError, match="requires a new --backup"):
        tool.run(db, apply=True)
    with pytest.raises(ValueError, match="--backup requires --apply"):
        tool.run(db, backup=tmp_path / "unused.db")
    plan = tool.run(db)["plan_sha256"]
    with pytest.raises(ValueError, match="expected-plan-sha256"):
        tool.run(db, apply=True, backup=tmp_path / "unused.db")
    with pytest.raises(ValueError, match="--expected-plan-sha256 requires --apply"):
        tool.run(db, expected_plan_sha256=plan)
    with pytest.raises(ValueError, match="must differ"):
        tool.run(db, apply=True, backup=db, expected_plan_sha256=plan, reserve_bytes=0)
    with pytest.raises(ValueError, match="non-negative"):
        tool.run(db, reserve_bytes=-1)
    assert _counts(db) == before


def test_apply_cancels_only_offtopic_tasks_and_preserves_device_controls(tmp_path):
    db = _db(tmp_path)
    before = _counts(db)
    backup = tmp_path / "radar.before-retire.db"
    review = tool.run(db)
    result = tool.run(
        db, apply=True, backup=backup, expected_plan_sha256=review["plan_sha256"], reserve_bytes=0
    )
    assert result["db_written"] is True and result["idempotent"] is True
    assert (result["cancelled_tasks"], result["deleted_reports"]) == (2, 5)
    assert result["backup_quick_check"] == result["db_quick_check"] == "ok"
    assert result["plan_sha256"] == review["plan_sha256"]
    assert result["second_pass_plan_sha256"] == tool.run(db)["plan_sha256"]
    assert result["remaining_pending_tasks"] == result["remaining_reports"] == 0
    assert result["work_remaining"] is False
    assert result["space_required_bytes"] >= tool._database_bytes(db)
    assert result["available_bytes"] >= result["space_required_bytes"]
    assert result["space_sufficient"] is True
    after = _counts(db)
    assert after["tasks"] == {"CANCELLED": 2, "DONE": 4}
    assert after["reports"] == 5
    assert after["remaining_subjects"] == ["K260821", "ev_contego", "ev_monarch", "ev_recall"]
    rows = {r[0]: r[1:] for r in after["task_rows"]}
    for task_id in ("event_research:ev_pharma:live", "event_research:ev_noise:live"):
        assert rows[task_id] == ("CANCELLED", None, tool.REASON)
    for task_id in ("event_research:ev_monarch:live", "event_research:ev_contego:live",
                    "event_research:ev_recall:live", "device_research:K260821:live"):
        assert rows[task_id] == ("DONE", '{"report_id":"keep"}', None)
    # Backup is the immutable pre-apply version and contains every original task/report.
    con = sqlite3.connect(backup)
    try:
        assert con.execute("SELECT COUNT(*) FROM research_report").fetchone()[0] == before["reports"]
        assert dict(con.execute("SELECT state,COUNT(*) FROM research_task GROUP BY state").fetchall()) == {"DONE": 6}
    finally:
        con.close()


def test_second_apply_is_noop_and_existing_backup_rejected(tmp_path):
    db = _db(tmp_path)
    used = tmp_path / "used.db"
    reviewed = tool.run(db)["plan_sha256"]
    tool.run(db, apply=True, backup=used, expected_plan_sha256=reviewed, reserve_bytes=0)
    with pytest.raises(FileExistsError, match="already exists"):
        tool.run(db, apply=True, backup=used, expected_plan_sha256=reviewed, reserve_bytes=0)
    fresh = tmp_path / "should-not-exist.db"
    after_plan = tool.run(db)["plan_sha256"]
    assert after_plan != reviewed
    second = tool.run(db, apply=True, backup=fresh, expected_plan_sha256=after_plan, reserve_bytes=0)
    assert second["db_written"] is False and second["work_remaining"] is False
    assert second["pending_tasks"] == second["reports_to_delete"] == 0
    assert not fresh.exists()
    assert second["off_topic_events_detected"] == 3
    assert second["cancelled_tasks_already"] == 2
    assert second["idempotent"] is True
    assert second["second_pass_plan_sha256"] == after_plan
    assert second["db_quick_check"] == "ok"
    clean_review = tool.run(db, reserve_bytes=10 ** 30)
    assert clean_review["space_required_bytes"] == 0
    assert clean_review["space_sufficient"] is True


def test_apply_under_wal_still_backs_up_pre_apply_rows(tmp_path):
    db = _db(tmp_path)
    con = sqlite3.connect(db)
    assert con.execute("PRAGMA journal_mode=WAL").fetchone()[0] == "wal"
    con.commit()
    con.close()
    before = _counts(db)
    reviewed = tool.run(db)["plan_sha256"]
    backup = tmp_path / "wal-before-retire.db"

    result = tool.run(
        db, apply=True, backup=backup, expected_plan_sha256=reviewed, reserve_bytes=0
    )

    assert result["db_written"] is True and result["idempotent"] is True
    assert result["work_remaining"] is False
    assert result["backup_quick_check"] == result["db_quick_check"] == "ok"
    backup_counts = _counts(backup)
    assert backup_counts["tasks"] == before["tasks"] == {"DONE": 6}
    assert backup_counts["reports"] == before["reports"]


def test_sec_explicit_biopharma_and_malformed_target_are_retired_but_device_and_sparse_controls_kept(tmp_path):
    db = _db(tmp_path)
    con = sqlite3.connect(db)
    events = [
        ("ev_sec_ambrx", "sec_edgar", "acquisition",
         "Johnson & Johnson 完成收购 Ambrx Biopharma",
         "Ambrx, a clinical-stage biopharmaceutical company developing antibody drug conjugates."),
        ("ev_sec_malformed", "sec_edgar", "acquisition",
         "Johnson & Johnson 收购 by the Company", "acquired by the Company in a business combination"),
        ("ev_sec_lantheus", "sec_edgar", "acquisition",
         "Lantheus 收购 from Life Molecular Imaging",
         "The asset is a clinical-stage radiotherapeutic and radiodiagnostic pair."),
        ("ev_sec_spr", "sec_edgar", "acquisition",
         "Medtronic 收购 SPR Therapeutics", "acquired all outstanding equity"),
        ("ev_sec_shockwave", "sec_edgar", "acquisition",
         "Johnson & Johnson 收购 Shockwave Medical Inc", "acquired all outstanding shares"),
        ("ev_sec_firefly", "sec_edgar", "acquisition",
         "Johnson & Johnson 完成收购 Firefly Bio", "completed acquisition of Firefly Bio, Inc."),
    ]
    con.executemany("INSERT INTO intel_event VALUES(?,?,?,?,?)", events)
    for subject in ("ev_sec_ambrx", "ev_sec_malformed"):
        con.execute("INSERT INTO research_task VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (f"event_research:{subject}:live", "event_research", subject, "DONE", subject,
                     '{"report_id":"old"}', None, None, None, "old"))
        con.executemany("INSERT INTO research_report VALUES(?,?,?,?)", [
            (f"event:{subject}:live", "event", subject, f"event_research:{subject}:live"),
            (f"event:{subject}:refresh", "event", subject, None),
        ])
    for subject in ("ev_sec_lantheus", "ev_sec_spr", "ev_sec_shockwave", "ev_sec_firefly"):
        con.execute("INSERT INTO research_task VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (f"event_research:{subject}:live", "event_research", subject, "DONE", subject,
                     '{"report_id":"keep"}', None, None, None, "old"))
        con.execute("INSERT INTO research_report VALUES(?,?,?,?)",
                    (f"event:{subject}:live", "event", subject, f"event_research:{subject}:live"))
    con.commit()
    con.close()
    backup = tmp_path / "radar.before-sec-retire.db"
    reviewed = tool.run(db)["plan_sha256"]
    result = tool.run(
        db, apply=True, backup=backup, expected_plan_sha256=reviewed, reserve_bytes=0
    )
    assert result["db_written"] is True and result["idempotent"] is True
    assert result["off_topic_events_detected"] == 5  # old generic/mixed3 + new explicit-SEC2
    assert (result["cancelled_tasks"], result["deleted_reports"]) == (4, 9)
    after = _counts(db)
    rows = {r[0]: r[1:] for r in after["task_rows"]}
    for subject in ("ev_sec_ambrx", "ev_sec_malformed"):
        assert rows[f"event_research:{subject}:live"] == ("CANCELLED", None, tool.REASON)
        assert subject not in after["remaining_subjects"]
    for subject in ("ev_sec_lantheus", "ev_sec_spr", "ev_sec_shockwave", "ev_sec_firefly"):
        assert rows[f"event_research:{subject}:live"] == ("DONE", '{"report_id":"keep"}', None)
        assert subject in after["remaining_subjects"]
    assert "ev_monarch" in after["remaining_subjects"] and "K260821" in after["remaining_subjects"]


def test_plan_digest_is_deterministic_and_changes_with_actionable_work(tmp_path):
    db = _db(tmp_path)
    first = tool.run(db)
    second = tool.run(db)
    assert len(first["plan_sha256"]) == 64
    assert first["plan_sha256"] == second["plan_sha256"]

    con = sqlite3.connect(db)
    con.execute(
        "UPDATE research_task SET label=? WHERE task_id=?",
        ("changed after review", "event_research:ev_noise:live"),
    )
    con.commit()
    con.close()
    changed = tool.run(db)
    assert changed["pending_tasks"] == first["pending_tasks"]
    assert changed["plan_sha256"] != first["plan_sha256"]


def test_stale_plan_refuses_before_backup_or_update(tmp_path):
    db = _db(tmp_path)
    stale = tool.run(db)["plan_sha256"]
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO research_report VALUES(?,?,?,?)",
        ("event:ev_orphan:late", "event", "ev_orphan", None),
    )
    con.commit()
    con.close()
    before = _counts(db)
    backup = tmp_path / "must-not-exist.db"

    with pytest.raises(ValueError, match="plan SHA-256 mismatch"):
        tool.run(db, apply=True, backup=backup, expected_plan_sha256=stale, reserve_bytes=0)

    assert _counts(db) == before
    assert not backup.exists()


def test_plan_change_between_dry_run_and_write_lock_refuses_before_backup(tmp_path, monkeypatch):
    db = _db(tmp_path)
    stale = tool.build_plan(db)
    con = sqlite3.connect(db)
    con.execute(
        "INSERT INTO research_report VALUES(?,?,?,?)",
        ("event:ev_orphan:race", "event", "ev_orphan", None),
    )
    con.commit()
    con.close()
    before = _counts(db)
    backup = tmp_path / "race-must-not-exist.db"
    # The already-reviewed read is stale, so only the in-transaction recomputation can catch the race.
    monkeypatch.setattr(tool, "build_plan", lambda _db: stale)

    with pytest.raises(ValueError, match="under write lock"):
        tool.run(db, apply=True, backup=backup, expected_plan_sha256=stale["plan_sha256"], reserve_bytes=0)

    assert _counts(db) == before
    assert not backup.exists()


def test_insufficient_backup_space_refuses_before_backup_or_update(tmp_path, monkeypatch):
    db = _db(tmp_path)
    reviewed = tool.run(db)["plan_sha256"]
    before = _counts(db)
    backup = tmp_path / "no-space.db"
    monkeypatch.setattr(tool.shutil, "disk_usage", lambda _path: SimpleNamespace(free=0, total=1, used=1))

    with pytest.raises(RuntimeError, match="insufficient backup space"):
        tool.run(db, apply=True, backup=backup, expected_plan_sha256=reviewed, reserve_bytes=1024)

    assert _counts(db) == before
    assert not backup.exists()


def test_dry_run_reports_insufficient_space_without_writing_or_raising(tmp_path):
    db = _db(tmp_path)
    before = _counts(db)
    review = tool.run(db, reserve_bytes=10 ** 30)
    assert review["db_written"] is False
    assert review["space_sufficient"] is False
    assert review["space_required_bytes"] == tool._database_bytes(db) + 10 ** 30
    assert _counts(db) == before
    assert list(tmp_path.glob("*.bak")) == []


def test_cli_json_dry_run_exposes_plan_digest_and_apply_requires_it(tmp_path, capsys):
    db = _db(tmp_path)
    assert tool.main(["--radar-db", str(db), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["mode"] == "dry-run"
    assert payload["pending_tasks"] == 2 and payload["reports_to_delete"] == 5
    assert len(payload["plan_sha256"]) == 64
    assert payload["space_required_bytes"] >= tool._database_bytes(db)
    assert payload["available_bytes"] >= payload["space_required_bytes"]
    assert payload["space_sufficient"] is True
    assert payload["space_check_path"] == str(db.parent)
    assert payload["idempotent"] is None

    with pytest.raises(SystemExit) as error:
        tool.main(["--radar-db", str(db), "--apply", "--backup", str(tmp_path / "missing-plan.db")])
    assert error.value.code == 2
    assert not (tmp_path / "missing-plan.db").exists()
