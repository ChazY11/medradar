#!/usr/bin/env python3
"""Guarded cleanup of off-topic automatic event-research dossiers.

The focus classifier already blocks future enqueue/refresh (PR #2351 and the
SEC explicit-biopharma rule).  This operator tool addresses rows created before
those gates: it cancels affected event_research tasks and removes all event
reports for the same off-topic subjects, including task_id-null refresh snapshots.

The default is a read-only plan with a deterministic SHA-256.  A real write
requires --apply, a new --backup path and the --expected-plan-sha256 printed by
the reviewed dry-run.  Under BEGIN IMMEDIATE the plan is recomputed and must
still match before free space is checked or a backup is written.  The backup
needs the current DB+WAL+SHM size plus a reserve (default 1 GiB), and must pass
quick_check before any UPDATE/DELETE.  Device/regulatory sources, device signals
and sparse SEC records are not touched; only explicit biopharma-only or
malformed-target SEC acquisitions join the generic/mixed-feed selection.  The
backup is the versioned rollback/audit artifact.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
REPO = _HERE.parents[2] if len(_HERE.parents) > 2 else None
if REPO is not None and str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

REASON = "retired_off_topic_event_research: subject fails deployed device-focus classifier"
DEFAULT_RESERVE_BYTES = 1024 ** 3


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _database_bytes(path: Path) -> int:
    total = 0
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(path) + suffix)
        if candidate.is_file():
            total += candidate.stat().st_size
    return total


def _canonical_sha256(value: Any) -> str:
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _quick_check(path: Path) -> str:
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    try:
        return str(con.execute("PRAGMA quick_check").fetchone()[0])
    finally:
        con.close()


def _backup(db: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _plan_from_connection(con: sqlite3.Connection) -> dict[str, Any]:
    from medradar.radar.event_focus import (FOCUS_OFF_TOPIC, GENERIC_NEWSWIRE_SOURCES,
                                             MIXED_FOCUS_SOURCES, classify_event)

    sources = tuple(dict.fromkeys((*GENERIC_NEWSWIRE_SOURCES, *MIXED_FOCUS_SOURCES)))
    marks = ",".join("?" for _ in sources)
    rows = con.execute(
        "SELECT event_id,source_id,event_type,title,summary FROM intel_event"
        " WHERE source_id LIKE 'news_prnews%' OR source_id IN (" + marks + ")"
        " OR (source_id='sec_edgar' AND event_type='acquisition')",
        sources).fetchall()
    off = []
    for row in rows:
        verdict = classify_event(dict(row))
        if verdict["focus"] == FOCUS_OFF_TOPIC:
            off.append({"event_id": str(row["event_id"]), "source_id": str(row["source_id"]),
                        "event_type": str(row["event_type"] or ""), "title": str(row["title"] or ""),
                        "reason": verdict["reason"]})
    ids = {item["event_id"] for item in off}
    tasks = []
    reports_by_subject: dict[str, int] = {}
    if ids:
        marks2 = ",".join("?" for _ in ids)
        task_rows = con.execute(
            "SELECT task_id,subject,state,label FROM research_task"
            f" WHERE kind='event_research' AND subject IN ({marks2}) ORDER BY task_id",
            tuple(sorted(ids))).fetchall()
        for row in task_rows:
            tasks.append({"task_id": row["task_id"], "subject": row["subject"],
                          "state": row["state"], "label": row["label"] or ""})
        report_rows = con.execute(
            "SELECT subject,COUNT(*) AS n FROM research_report"
            f" WHERE kind='event' AND subject IN ({marks2}) GROUP BY subject ORDER BY subject",
            tuple(sorted(ids))).fetchall()
        reports_by_subject = {row["subject"]: int(row["n"]) for row in report_rows}
    pending_tasks = [t for t in tasks if str(t["state"]) != "CANCELLED"]
    report_total = sum(reports_by_subject.values())
    plan = {
        "off_topic_events_detected": len(off),
        "pending_tasks": len(pending_tasks),
        "cancelled_tasks_already": len(tasks) - len(pending_tasks),
        "reports_to_delete": report_total,
        "work_remaining": bool(pending_tasks or report_total),
        "off_topic_events": sorted(off, key=lambda x: x["event_id"]),
        "tasks": pending_tasks,
        "reports_by_subject": reports_by_subject,
    }
    plan["plan_sha256"] = _canonical_sha256({
        "off_topic_events": plan["off_topic_events"],
        "tasks": plan["tasks"],
        "reports_by_subject": plan["reports_by_subject"],
    })
    return plan


def build_plan(db: Path) -> dict[str, Any]:
    con = sqlite3.connect(f"file:{Path(db).resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        return _plan_from_connection(con)
    finally:
        con.close()


def run(
    db_path: str | Path,
    *,
    apply: bool = False,
    backup: str | Path | None = None,
    expected_plan_sha256: str | None = None,
    reserve_bytes: int = DEFAULT_RESERVE_BYTES,
) -> dict[str, Any]:
    db = Path(db_path)
    if not db.is_file():
        raise FileNotFoundError(db)
    if reserve_bytes < 0:
        raise ValueError("reserve_bytes must be non-negative")
    if apply and backup is None:
        raise ValueError("apply requires a new --backup path")
    if apply and not expected_plan_sha256:
        raise ValueError("apply requires --expected-plan-sha256 from a reviewed dry-run")
    if backup is not None and not apply:
        raise ValueError("--backup requires --apply")
    if expected_plan_sha256 is not None and not apply:
        raise ValueError("--expected-plan-sha256 requires --apply")
    target = Path(backup).resolve() if backup is not None else None
    if apply and target == db.resolve():
        raise ValueError("backup path must differ from database path")
    if apply and target is not None and target.exists():
        raise FileExistsError(f"backup path already exists: {target}")
    plan = build_plan(db)
    result: dict[str, Any] = {
        "mode": "apply" if apply else "dry-run",
        "db": str(db.resolve()),
        "db_written": False,
        "backup_path": None,
        "backup_quick_check": None,
        "space_required_bytes": None,
        "available_bytes": None,
        "space_sufficient": None,
        "space_check_path": None,
        "reserve_bytes": reserve_bytes,
        "cancelled_tasks": 0,
        "deleted_reports": 0,
        "second_pass_plan_sha256": None,
        "idempotent": None,
        **plan,
    }
    if not apply:
        database_bytes = _database_bytes(db)
        required = database_bytes + reserve_bytes if plan["work_remaining"] else 0
        usage = shutil.disk_usage(db.parent)
        result.update(
            space_required_bytes=required,
            available_bytes=usage.free,
            space_sufficient=usage.free >= required,
            space_check_path=str(db.parent),
        )
        return result
    assert expected_plan_sha256 is not None
    if plan["plan_sha256"] != expected_plan_sha256:
        raise ValueError(
            "plan SHA-256 mismatch: database changed since reviewed dry-run "
            f"(expected {expected_plan_sha256}, current {plan['plan_sha256']})"
        )
    if not plan["work_remaining"]:
        result.update(
            remaining_pending_tasks=0,
            remaining_reports=0,
            second_pass_plan_sha256=plan["plan_sha256"],
            idempotent=True,
            db_quick_check=_quick_check(db),
        )
        return result
    assert target is not None
    target.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db), isolation_level=None, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        con.execute("BEGIN IMMEDIATE")
        try:
            current = _plan_from_connection(con)
            if current["plan_sha256"] != expected_plan_sha256:
                raise ValueError(
                    "plan SHA-256 mismatch under write lock: database changed since reviewed dry-run "
                    f"(expected {expected_plan_sha256}, current {current['plan_sha256']})"
                )
            database_bytes = _database_bytes(db)
            required = database_bytes + reserve_bytes
            usage = shutil.disk_usage(target.parent)
            result.update(
                space_required_bytes=required,
                available_bytes=usage.free,
                space_sufficient=usage.free >= required,
                space_check_path=str(target.parent),
            )
            if usage.free < required:
                raise RuntimeError(
                    f"insufficient backup space: require {required} bytes, available {usage.free} bytes"
                )
            _backup(db, target)
            check = _quick_check(target)
            result["backup_path"] = str(target)
            result["backup_quick_check"] = check
            if check != "ok":
                raise RuntimeError(f"backup quick_check failed: {check}")

            con.execute("CREATE TEMP TABLE IF NOT EXISTS _retire_offtopic(subject TEXT PRIMARY KEY)")
            con.execute("DELETE FROM _retire_offtopic")
            con.executemany("INSERT INTO _retire_offtopic(subject) VALUES(?)",
                            [(item["event_id"],) for item in current["off_topic_events"]])
            cur = con.execute(
                "UPDATE research_task SET state='CANCELLED', result=NULL, last_error=?,"
                " lease_owner=NULL, lease_until=NULL, updated_at=?"
                " WHERE kind='event_research' AND state<>'CANCELLED'"
                " AND subject IN (SELECT subject FROM _retire_offtopic)",
                (REASON, _now()))
            cancelled = int(cur.rowcount or 0)
            cur = con.execute(
                "DELETE FROM research_report WHERE kind='event'"
                " AND subject IN (SELECT subject FROM _retire_offtopic)")
            deleted = int(cur.rowcount or 0)
            if cancelled != current["pending_tasks"] or deleted != current["reports_to_delete"]:
                raise RuntimeError(
                    f"plan mismatch: tasks {cancelled}/{current['pending_tasks']}, "
                    f"reports {deleted}/{current['reports_to_delete']}")
            remaining_reports = int(con.execute(
                "SELECT COUNT(*) FROM research_report WHERE kind='event'"
                " AND subject IN (SELECT subject FROM _retire_offtopic)").fetchone()[0])
            remaining_tasks = int(con.execute(
                "SELECT COUNT(*) FROM research_task WHERE kind='event_research' AND state<>'CANCELLED'"
                " AND subject IN (SELECT subject FROM _retire_offtopic)").fetchone()[0])
            if remaining_reports or remaining_tasks:
                raise RuntimeError(f"post-check failed: reports={remaining_reports} tasks={remaining_tasks}")
            con.commit()
            result.update(current)
            result.update(cancelled_tasks=cancelled, deleted_reports=deleted, db_written=True)
        except Exception:
            con.rollback()
            raise
    finally:
        con.close()
    after = build_plan(db)
    result["remaining_pending_tasks"] = after["pending_tasks"]
    result["remaining_reports"] = after["reports_to_delete"]
    result["idempotent"] = not after["work_remaining"]
    result["second_pass_plan_sha256"] = after["plan_sha256"]
    result["work_remaining"] = after["work_remaining"]
    result["db_quick_check"] = _quick_check(db)
    if not result["idempotent"]:
        raise RuntimeError(
            "post-apply idempotence check failed: "
            f"{after['pending_tasks']} tasks / {after['reports_to_delete']} reports remain"
        )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup", help="new complete SQLite backup path required with --apply")
    parser.add_argument("--expected-plan-sha256", help="plan_sha256 printed by the reviewed read-only dry-run")
    parser.add_argument("--reserve-bytes", type=int, default=DEFAULT_RESERVE_BYTES,
                        help="free-space reserve beyond current DB+WAL+SHM size (default 1 GiB)")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run(
            args.radar_db,
            apply=args.apply,
            backup=args.backup,
            expected_plan_sha256=args.expected_plan_sha256,
            reserve_bytes=args.reserve_bytes,
        )
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"{result['mode']}: events={result['off_topic_events_detected']} tasks={result['pending_tasks']} "
              f"reports={result['reports_to_delete']} db_written={result['db_written']} backup={result['backup_path']}")
        print(f"plan_sha256={result['plan_sha256']}")
        if args.apply:
            print(f"cancelled={result['cancelled_tasks']} deleted_reports={result['deleted_reports']} "
                  f"idempotent={result.get('idempotent')} quick_check={result.get('db_quick_check')} "
                  f"second_pass_plan_sha256={result.get('second_pass_plan_sha256')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
