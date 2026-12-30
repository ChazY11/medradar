#!/usr/bin/env python3
"""Guarded cleanup of off-topic automatic event-research dossiers.

The focus classifier already blocks future enqueue/refresh (PR #2351 and the
SEC explicit-biopharma rule).  This operator tool addresses rows created before
those gates: it cancels affected event_research tasks and removes all event
reports for the same off-topic subjects, including task_id-null refresh snapshots.

The default is a read-only plan.  A real write requires both --apply and a new
--backup path.  The complete SQLite backup must pass quick_check before the
transaction starts.  Device/regulatory sources, device signals and sparse SEC
records are not touched; only explicit biopharma-only or malformed-target SEC
acquisitions join the generic/mixed-feed selection.  The backup is the versioned
rollback/audit artifact.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
REPO = _HERE.parents[2] if len(_HERE.parents) > 2 else None
if REPO is not None and str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

REASON = "retired_off_topic_event_research: subject fails deployed device-focus classifier"


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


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


def build_plan(db: Path) -> dict[str, Any]:
    from medradar.radar.event_focus import (FOCUS_OFF_TOPIC, GENERIC_NEWSWIRE_SOURCES,
                                             MIXED_FOCUS_SOURCES, classify_event)

    con = sqlite3.connect(f"file:{Path(db).resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    try:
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
        return {
            "off_topic_events_detected": len(off),
            "pending_tasks": len(pending_tasks),
            "cancelled_tasks_already": len(tasks) - len(pending_tasks),
            "reports_to_delete": report_total,
            "work_remaining": bool(pending_tasks or report_total),
            "off_topic_events": sorted(off, key=lambda x: x["event_id"]),
            "tasks": pending_tasks,
            "reports_by_subject": reports_by_subject,
        }
    finally:
        con.close()


def run(db_path: str | Path, *, apply: bool = False, backup: str | Path | None = None) -> dict[str, Any]:
    db = Path(db_path)
    if not db.is_file():
        raise FileNotFoundError(db)
    if apply and backup is None:
        raise ValueError("apply requires a new --backup path")
    if backup is not None and not apply:
        raise ValueError("--backup requires --apply")
    target = Path(backup).resolve() if backup is not None else None
    if apply and target is not None and target.exists():
        raise FileExistsError(f"backup path already exists: {target}")
    plan = build_plan(db)
    result: dict[str, Any] = {
        "mode": "apply" if apply else "dry-run",
        "db": str(db.resolve()),
        "db_written": False,
        "backup_path": None,
        "backup_quick_check": None,
        "cancelled_tasks": 0,
        "deleted_reports": 0,
        **plan,
    }
    if not apply or not plan["work_remaining"]:
        return result
    assert target is not None
    _backup(db, target)
    check = _quick_check(target)
    if check != "ok":
        raise RuntimeError(f"backup quick_check failed: {check}")
    result["backup_path"] = str(target)
    result["backup_quick_check"] = check

    con = sqlite3.connect(str(db), timeout=30)
    try:
        con.execute("BEGIN IMMEDIATE")
        con.execute("CREATE TEMP TABLE IF NOT EXISTS _retire_offtopic(subject TEXT PRIMARY KEY)")
        con.execute("DELETE FROM _retire_offtopic")
        con.executemany("INSERT INTO _retire_offtopic(subject) VALUES(?)",
                        [(item["event_id"],) for item in plan["off_topic_events"]])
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
        if cancelled != plan["pending_tasks"] or deleted != plan["reports_to_delete"]:
            raise RuntimeError(
                f"plan mismatch: tasks {cancelled}/{plan['pending_tasks']}, reports {deleted}/{plan['reports_to_delete']}")
        remaining_reports = int(con.execute(
            "SELECT COUNT(*) FROM research_report WHERE kind='event'"
            " AND subject IN (SELECT subject FROM _retire_offtopic)").fetchone()[0])
        remaining_tasks = int(con.execute(
            "SELECT COUNT(*) FROM research_task WHERE kind='event_research' AND state<>'CANCELLED'"
            " AND subject IN (SELECT subject FROM _retire_offtopic)").fetchone()[0])
        if remaining_reports or remaining_tasks:
            raise RuntimeError(f"post-check failed: reports={remaining_reports} tasks={remaining_tasks}")
        con.commit()
        result["cancelled_tasks"] = cancelled
        result["deleted_reports"] = deleted
        result["db_written"] = True
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    after = build_plan(db)
    result["remaining_pending_tasks"] = after["pending_tasks"]
    result["remaining_reports"] = after["reports_to_delete"]
    result["idempotent"] = not after["work_remaining"]
    result["db_quick_check"] = _quick_check(db)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--backup", help="new complete SQLite backup path required with --apply")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = run(args.radar_db, apply=args.apply, backup=args.backup)
    except (ValueError, FileExistsError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"{result['mode']}: events={result['off_topic_events_detected']} tasks={result['pending_tasks']} "
              f"reports={result['reports_to_delete']} db_written={result['db_written']} backup={result['backup_path']}")
        if args.apply:
            print(f"cancelled={result['cancelled_tasks']} deleted_reports={result['deleted_reports']} "
                  f"idempotent={result.get('idempotent')} quick_check={result.get('db_quick_check')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
