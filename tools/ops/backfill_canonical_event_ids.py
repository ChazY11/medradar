#!/usr/bin/env python3
"""Backfill intel_event.canonical_event_id from extra_json (read-only by default).

The default mode computes a plan and never opens the database writable. Applying updates:

    python tools/ops/backfill_canonical_event_ids.py --store DB --apply --backup NEW_BACKUP.sqlite

requires a new backup path, creates a complete SQLite backup before any change, updates only the
canonical_event_id column in one transaction, and reports a second-pass count for idempotence.
It never deletes or merges events and never changes first_detected_at.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from medradar.intelligence.events.schema import canonical_event_id  # noqa: E402


def _plan(connection: sqlite3.Connection, has_canonical: bool) -> tuple[list[dict], dict[str, list[str]]]:
    stored = "canonical_event_id" if has_canonical else "NULL AS canonical_event_id"
    updates: list[dict] = []
    groups: dict[str, list[str]] = {}
    for row in connection.execute(
        f"SELECT event_id, extra_json, {stored} FROM intel_event ORDER BY event_id"
    ):
        event_id, extra_raw, old = row[0], row[1], row[2]
        try:
            extra = json.loads(extra_raw or "{}")
        except (TypeError, ValueError):
            extra = {}
        canonical = canonical_event_id(extra)
        if canonical and canonical != old:
            updates.append({"event_id": event_id, "old": old, "new": canonical})
        if canonical:
            groups.setdefault(canonical, []).append(event_id)
    return updates, groups


def _summary(mode: str, updates: list[dict], groups: dict[str, list[str]], **extra) -> dict:
    duplicates = {key: ids for key, ids in groups.items() if len(ids) > 1}
    out = {
        "schema": "medradar.canonical_backfill.v1",
        "mode": mode,
        "canonical_groups": len(groups),
        "duplicate_groups": len(duplicates),
        "duplicate_excess_rows": sum(len(ids) - 1 for ids in duplicates.values()),
        "updates": len(updates),
        "sample_updates": updates[:10],
        "boundary": "Fills canonical_event_id only; never deletes/merges rows or changes discovery times.",
    }
    out.update(extra)
    return out


def _emit(report: dict, report_path: str | None) -> None:
    text = json.dumps(report, ensure_ascii=False, indent=1)
    if report_path:
        Path(report_path).write_text(text + "\n", encoding="utf-8")
    print(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backfill_canonical_event_ids")
    parser.add_argument("--store", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--apply", action="store_true", help="write after creating required backup; default is read-only plan")
    parser.add_argument("--backup", default="", help="new SQLite backup path; required with --apply")
    parser.add_argument("--report", default="", help="optional JSON report path")
    args = parser.parse_args(argv)

    store = Path(args.store)
    if not store.is_file():
        parser.error(f"store not found: {store}")
    if args.backup and not args.apply:
        parser.error("--backup is only valid with --apply")
    if args.apply and not args.backup:
        parser.error("--apply requires --backup NEW_BACKUP.sqlite")

    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    if not args.apply:
        uri = "file:" + store.resolve().as_posix() + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=30)
        try:
            has_canonical = "canonical_event_id" in {r[1] for r in connection.execute("PRAGMA table_info(intel_event)")}
            updates, groups = _plan(connection, has_canonical)
        finally:
            connection.close()
        report = _summary(
            "dry_run", updates, groups, store=str(store), applied=False,
            has_canonical_column=has_canonical, backup_path=None, second_pass_updates=None,
            generated_at=now,
        )
        _emit(report, args.report)
        return 0

    backup = Path(args.backup)
    if backup.exists():
        parser.error(f"backup path already exists: {backup}")
    backup.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(store), timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        backup_connection = sqlite3.connect(str(backup))
        try:
            connection.backup(backup_connection)
        finally:
            backup_connection.close()
        check = sqlite3.connect("file:" + backup.resolve().as_posix() + "?mode=ro", uri=True)
        try:
            backup_quick_check = check.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            check.close()
        if backup_quick_check != "ok":
            raise RuntimeError(f"backup quick_check failed: {backup_quick_check}")

        columns = {r[1] for r in connection.execute("PRAGMA table_info(intel_event)")}
        added_column = False
        if "canonical_event_id" not in columns:
            connection.execute("ALTER TABLE intel_event ADD COLUMN canonical_event_id TEXT")
            connection.commit()
            added_column = True

        connection.execute("BEGIN IMMEDIATE")
        updates, groups = _plan(connection, True)
        for item in updates:
            connection.execute(
                "UPDATE intel_event SET canonical_event_id=? WHERE event_id=?",
                (item["new"], item["event_id"]),
            )
        connection.commit()
        second_updates, _ = _plan(connection, True)
        report = _summary(
            "apply", updates, groups, store=str(store), applied=True,
            backup_path=str(backup), backup_quick_check=backup_quick_check,
            added_canonical_column=added_column, updated_rows=len(updates),
            second_pass_updates=len(second_updates), idempotent=(len(second_updates) == 0),
            generated_at=now,
        )
        _emit(report, args.report)
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())
