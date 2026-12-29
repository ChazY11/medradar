#!/usr/bin/env python3
"""Bounded, recall-only official-window reconciliation. Read-only by default.

    python tools/ops/backfill_fda_recall_window.py --db radar.db \
        --since 2026-10-01 --until 2026-10-20 --json

The dry run fetches only openFDA device/recall for the explicit window, builds
the normal recall events and compares their official product_res_numbers with
stored openfda_recall rows. It writes neither the database nor a backup.

Approved application requires ``--apply --backup NEW_PATH``. A complete SQLite
backup must pass PRAGMA quick_check=ok before the first write. Only missing
official recall numbers are inserted through EventStore, with the real current
first_detected_at; existing rows and every other source are left alone. Any
exception or incomplete post-state restores the backup.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from medradar.intelligence.events import regulatory  # noqa: E402
from medradar.intelligence.events.store import EventStore  # noqa: E402

SOURCE_ID = "openfda_recall"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _quick_check(path: Path) -> str:
    con = sqlite3.connect(f"file:{path.resolve().as_posix()}?mode=ro", uri=True)
    try:
        rows = [str(row[0]) for row in con.execute("PRAGMA quick_check")]
        return "; ".join(rows) if rows else "no-result"
    finally:
        con.close()


def _stored_recall_numbers(db: Path) -> set[str]:
    con = sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True, timeout=15)
    try:
        out: set[str] = set()
        for (raw,) in con.execute("SELECT extra_json FROM intel_event WHERE source_id=?", (SOURCE_ID,)):
            try:
                extra = json.loads(raw or "{}")
            except (TypeError, ValueError):
                continue
            if isinstance(extra, dict) and str(extra.get("recall_number") or "").strip():
                out.add(str(extra["recall_number"]).strip())
        return out
    finally:
        con.close()


def _backup(db: Path, backup: Path) -> None:
    backup.parent.mkdir(parents=True, exist_ok=True)
    src = sqlite3.connect(f"file:{db.resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(backup)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _restore(db: Path, backup: Path) -> None:
    src = sqlite3.connect(f"file:{backup.resolve().as_posix()}?mode=ro", uri=True, timeout=30)
    dst = sqlite3.connect(str(db), timeout=30)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def run(db: str | Path, since: date, until: date, *, apply: bool = False,
        backup: str | Path | None = None, limit: int = 999) -> dict[str, Any]:
    if since > until:
        raise ValueError("since must be on or before until")
    path = Path(db).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if apply and backup is None:
        raise ValueError("apply requires a new backup path")
    backup_path = Path(backup).resolve() if backup else None
    if apply and backup_path.exists():
        raise FileExistsError(f"backup path already exists: {backup_path}")

    window = regulatory.collect_endpoint(
        "recall", "event_date_posted", since=since, until=until, limit=limit)
    built = regulatory._events_from_recall(window.rows, window=window.window_days)
    by_number: dict[str, Any] = {}
    for event in built:
        number = str(event.extra.get("recall_number") or "").strip()
        if number:
            by_number[number] = event
    stored = _stored_recall_numbers(path)
    official = set(by_number)
    missing = sorted(official - stored)
    result: dict[str, Any] = {
        "mode": "apply" if apply else "dry-run",
        "db": str(path),
        "source_id": SOURCE_ID,
        "since": since.isoformat(), "until": until.isoformat(),
        "official_rows": len(window.rows),
        "unique_official_recall_numbers": len(official),
        "events_built": len(built),
        "stored_official_recall_numbers": len(stored),
        "already_present_official_ids": len(official & stored),
        "missing_official_ids_count": len(missing),
        "missing_official_ids": missing,
        "generated_at": _now(),
        "db_written": False, "backup_path": None, "backup_quick_check": None,
        "inserted": 0, "updated": 0, "verified": 0,
        "missing_after": None, "idempotent": None,
    }
    if not apply or not missing:
        result["missing_after"] = len(missing)
        result["idempotent"] = len(missing) == 0
        return result

    assert backup_path is not None
    _backup(path, backup_path)
    check = _quick_check(backup_path)
    if check != "ok":
        raise RuntimeError(f"backup quick_check failed: {check}")
    result["backup_path"] = str(backup_path)
    result["backup_quick_check"] = check
    result["db_written"] = True
    counts = {"inserted": 0, "updated": 0, "verified": 0}
    try:
        with EventStore(path) as store:
            for number in missing:
                status = store.upsert(by_number[number], source_id=SOURCE_ID)
                counts[status] += 1
        after = _stored_recall_numbers(path)
        missing_after = sorted(official - after)
        if missing_after:
            raise RuntimeError(f"post-apply verification still missing {len(missing_after)} official ids")
    except Exception as exc:
        restore_error: Exception | None = None
        try:
            _restore(path, backup_path)
        except Exception as restore_exc:  # preserve both failures
            restore_error = restore_exc
        suffix = f"; restore also failed: {type(restore_error).__name__}" if restore_error else "; backup restored"
        raise RuntimeError(f"apply failed: {type(exc).__name__}{suffix}") from exc
    result.update(counts)
    result["missing_after"] = len(missing_after)
    result["idempotent"] = not missing_after
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backfill_fda_recall_window", description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--since", required=True, help="inclusive YYYY-MM-DD")
    parser.add_argument("--until", required=True, help="inclusive YYYY-MM-DD")
    parser.add_argument("--limit", type=int, default=999)
    parser.add_argument("--apply", action="store_true", help="write missing rows; requires --backup NEW_PATH")
    parser.add_argument("--backup", help="new SQLite backup created and quick-checked before any write")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    if args.apply and not args.backup:
        parser.error("--apply requires --backup NEW_PATH")
    if args.backup and not args.apply:
        parser.error("--backup requires --apply")
    try:
        result = run(args.db, date.fromisoformat(args.since), date.fromisoformat(args.until),
                     apply=args.apply, backup=args.backup, limit=args.limit)
    except ValueError as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"  {result['mode']}: official={result['unique_official_recall_numbers']} "
              f"present={result['already_present_official_ids']} missing={result['missing_official_ids_count']} "
              f"inserted={result['inserted']} missing_after={result['missing_after']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
