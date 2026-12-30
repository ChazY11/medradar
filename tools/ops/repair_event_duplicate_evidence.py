#!/usr/bin/env python3
"""Remove exact duplicate Evidence objects from existing intel_event rows.

Only one deterministic class qualifies: two evidence dictionaries in the same
event with identical (url, location, quote). Retrieval timestamps do not make an
otherwise identical proof distinct. The first occurrence and its order are kept.

The default mode opens SQLite read-only and reports a plan SHA-256. Apply
requires both a new backup path and the plan SHA from the reviewed dry-run.
Under BEGIN IMMEDIATE the plan is recomputed, backup space is checked, a new
backup is taken and quick-checked, then each UPDATE is guarded by the original
evidence_json and content_signature. Only evidence_json, content_signature
(cleared for EventStore re-signing) and updated_at change. The transaction is
atomic; a read-only second pass must report zero remaining plan items.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_RESERVE_BYTES = 1024 ** 3


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _sqlite_quick_check(path: str | Path) -> str:
    resolved = Path(path).resolve()
    con = sqlite3.connect(f"file:{resolved.as_posix()}?mode=ro", uri=True)
    try:
        rows = [str(row[0]) for row in con.execute("PRAGMA quick_check")]
        return "; ".join(rows) if rows else "no-result"
    finally:
        con.close()


def _evidence_identity(item: dict[str, Any]) -> tuple[str, str, str]:
    return (
        str(item.get("url") or ""),
        str(item.get("location") or ""),
        str(item.get("quote") or ""),
    )


def _normalise_evidence(evidence: list[Any]) -> tuple[list[Any], list[int], int, int]:
    """Return kept items, removed indexes, non-dict count, blank-identity count."""
    kept: list[Any] = []
    removed: list[int] = []
    seen: set[tuple[str, str, str]] = set()
    non_dict = blank_identity = 0
    for index, item in enumerate(evidence):
        if not isinstance(item, dict):
            non_dict += 1
            kept.append(item)
            continue
        identity = _evidence_identity(item)
        if identity == ("", "", ""):
            # Malformed anonymous objects are never collapsed into one another.
            blank_identity += 1
            kept.append(item)
            continue
        if identity in seen:
            removed.append(index)
            continue
        seen.add(identity)
        kept.append(item)
    return kept, removed, non_dict, blank_identity


def _plan_from_connection(con: sqlite3.Connection) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    rows = con.execute(
        "SELECT event_id,source_id,event_type,evidence_json,content_signature,updated_at "
        "FROM intel_event ORDER BY event_id"
    ).fetchall()
    changes: list[dict[str, Any]] = []
    by_source: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    by_type: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    scanned = invalid_json = nonlist = non_dict = blank_identity = 0
    for row in rows:
        scanned += 1
        original = row[3]
        try:
            evidence = json.loads(original or "[]")
        except (TypeError, ValueError):
            invalid_json += 1
            continue
        if not isinstance(evidence, list):
            nonlist += 1
            continue
        kept, removed, row_non_dict, row_blank = _normalise_evidence(evidence)
        non_dict += row_non_dict
        blank_identity += row_blank
        if not removed:
            continue
        normalized = json.dumps(kept, ensure_ascii=False)
        change = {
            "event_id": row[0],
            "source_id": row[1],
            "event_type": row[2],
            "original_evidence_json": original,
            "normalized_evidence_json": normalized,
            "original_content_signature": row[4],
            "original_updated_at": row[5],
            "before_items": len(evidence),
            "after_items": len(kept),
            "removed_count": len(removed),
            "removed_indexes": removed,
        }
        changes.append(change)
        counts = by_source[change["source_id"]]
        counts[0] += 1
        counts[1] += len(removed)
        counts = by_type[change["event_type"]]
        counts[0] += 1
        counts[1] += len(removed)
    material = [
        {
            "event_id": change["event_id"],
            "original_evidence_json": change["original_evidence_json"],
            "normalized_evidence_json": change["normalized_evidence_json"],
        }
        for change in changes
    ]
    plan_sha256 = hashlib.sha256(
        json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    plan = {
        "scanned_events": scanned,
        "changed_events": len(changes),
        "changed_items": sum(change["removed_count"] for change in changes),
        "invalid_json_events": invalid_json,
        "nonlist_evidence_events": nonlist,
        "non_dict_items_preserved": non_dict,
        "blank_identity_items_preserved": blank_identity,
        "changed_events_by_source": {k: v[0] for k, v in sorted(by_source.items())},
        "removed_items_by_source": {k: v[1] for k, v in sorted(by_source.items())},
        "changed_events_by_type": {k: v[0] for k, v in sorted(by_type.items())},
        "removed_items_by_type": {k: v[1] for k, v in sorted(by_type.items())},
        "plan_sha256": plan_sha256,
        "sample_changes": [
            {
                "event_id": change["event_id"],
                "source_id": change["source_id"],
                "event_type": change["event_type"],
                "before_items": change["before_items"],
                "after_items": change["after_items"],
                "removed_indexes": change["removed_indexes"],
            }
            for change in changes[:10]
        ],
    }
    return plan, changes


def _database_bytes(path: Path) -> int:
    total = 0
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(path) + suffix)
        if candidate.is_file():
            total += candidate.stat().st_size
    return total


def run(
    db: str | Path,
    *,
    apply: bool = False,
    backup: str | Path | None = None,
    expected_plan_sha256: str | None = None,
    reserve_bytes: int = DEFAULT_RESERVE_BYTES,
) -> dict[str, Any]:
    path = Path(db).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if reserve_bytes < 0:
        raise ValueError("reserve_bytes must be non-negative")
    backup_path: Path | None = None
    if apply:
        if not backup:
            raise ValueError("apply requires a new backup path")
        if not expected_plan_sha256:
            raise ValueError("apply requires --expected-plan-sha256 from a reviewed dry-run")
        backup_path = Path(backup).resolve()
        if backup_path == path:
            raise ValueError("backup path must differ from database path")
        if backup_path.exists():
            raise FileExistsError(f"backup path already exists: {backup_path}")

    result: dict[str, Any] = {
        "mode": "apply" if apply else "dry-run",
        "db": str(path),
        "backup_path": None,
        "backup_quick_check": None,
        "space_required_bytes": None,
        "available_bytes": None,
        "space_sufficient": None,
        "applied_events": 0,
        "applied_items": 0,
        "content_signatures_cleared_for_resign": 0,
        "apply_timestamp_utc": None,
        "second_pass_changed_events": None,
        "second_pass_changed_items": None,
        "second_pass_plan_sha256": None,
        "idempotent": None,
    }

    if not apply:
        con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30)
        try:
            plan, _changes = _plan_from_connection(con)
        finally:
            con.close()
        result.update(plan)
        return result

    assert backup_path is not None and expected_plan_sha256
    backup_path.parent.mkdir(parents=True, exist_ok=True)
    stamp = _now()
    con = sqlite3.connect(str(path), isolation_level=None, timeout=30)
    try:
        con.execute("BEGIN IMMEDIATE")
        try:
            plan, changes = _plan_from_connection(con)
            if plan["changed_events"] == 0:
                raise ValueError("no planned changes remain; refusing a no-op apply")
            if plan["plan_sha256"] != expected_plan_sha256:
                raise ValueError(
                    "plan SHA-256 mismatch: database changed since reviewed dry-run "
                    f"(expected {expected_plan_sha256}, current {plan['plan_sha256']})"
                )
            database_bytes = _database_bytes(path)
            required = database_bytes + reserve_bytes
            usage = shutil.disk_usage(backup_path.parent)
            result.update(
                space_required_bytes=required,
                available_bytes=usage.free,
                space_sufficient=usage.free >= required,
            )
            if usage.free < required:
                raise RuntimeError(
                    f"insufficient backup space: require {required} bytes, available {usage.free} bytes"
                )

            source = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=30)
            target = sqlite3.connect(str(backup_path))
            try:
                source.backup(target)
            finally:
                target.close()
                source.close()
            backup_check = _sqlite_quick_check(backup_path)
            result["backup_path"] = str(backup_path)
            result["backup_quick_check"] = backup_check
            if backup_check != "ok":
                raise RuntimeError(f"backup quick_check failed: {backup_check}")

            for change in changes:
                cursor = con.execute(
                    "UPDATE intel_event SET evidence_json=?, content_signature=NULL, updated_at=? "
                    "WHERE event_id=? AND evidence_json=? AND content_signature IS ?",
                    (
                        change["normalized_evidence_json"],
                        stamp,
                        change["event_id"],
                        change["original_evidence_json"],
                        change["original_content_signature"],
                    ),
                )
                if cursor.rowcount != 1:
                    raise RuntimeError(
                        f"compare-and-swap failed for {change['event_id']}: updated {cursor.rowcount} rows"
                    )
            con.commit()
        except Exception:
            con.rollback()
            raise
    finally:
        con.close()

    result.update(plan)
    result.update(
        applied_events=plan["changed_events"],
        applied_items=plan["changed_items"],
        content_signatures_cleared_for_resign=plan["changed_events"],
        apply_timestamp_utc=stamp,
    )
    second = run(path, apply=False)
    result["second_pass_changed_events"] = second["changed_events"]
    result["second_pass_changed_items"] = second["changed_items"]
    result["second_pass_plan_sha256"] = second["plan_sha256"]
    result["idempotent"] = second["changed_events"] == 0 and second["changed_items"] == 0
    if not result["idempotent"]:
        raise RuntimeError(
            "post-apply idempotence check failed: "
            f"{second['changed_events']} events / {second['changed_items']} items still change"
        )
    return result


def main(argv: Iterable[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="repair_event_duplicate_evidence", description=__doc__)
    ap.add_argument("--db", required=True, help="radar.db path")
    ap.add_argument("--apply", action="store_true", help="write changes; requires --backup and reviewed plan SHA")
    ap.add_argument("--backup", help="NEW SQLite backup path created before any UPDATE")
    ap.add_argument("--expected-plan-sha256", help="plan_sha256 printed by the reviewed read-only dry-run")
    ap.add_argument("--reserve-bytes", type=int, default=DEFAULT_RESERVE_BYTES,
                    help="free-space reserve beyond current DB+WAL+SHM size (default 1 GiB)")
    ap.add_argument("--json", action="store_true", help="print full JSON report")
    args = ap.parse_args(list(argv) if argv is not None else None)
    if args.apply and not args.backup:
        ap.error("--apply requires --backup NEW_PATH")
    if args.apply and not args.expected_plan_sha256:
        ap.error("--apply requires --expected-plan-sha256 from a reviewed dry-run")
    if not args.apply and (args.backup or args.expected_plan_sha256):
        ap.error("--backup/--expected-plan-sha256 are valid only with --apply")
    result = run(
        args.db,
        apply=args.apply,
        backup=args.backup,
        expected_plan_sha256=args.expected_plan_sha256,
        reserve_bytes=args.reserve_bytes,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(
            f"  {result['mode']}: scanned {result['scanned_events']} events · changed {result['changed_events']} "
            f"events / removed {result['changed_items']} exact duplicate Evidence items"
        )
        print(f"  plan SHA-256: {result['plan_sha256']}")
        print(f"  changed by source: {json.dumps(result['changed_events_by_source'], ensure_ascii=False)}")
        if result["mode"] == "apply":
            print(
                f"  backup quick_check: {result['backup_quick_check']} · "
                f"second pass changed {result['second_pass_changed_events']} events / "
                f"{result['second_pass_changed_items']} items · idempotent={result['idempotent']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
