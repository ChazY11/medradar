#!/usr/bin/env python3
"""Guarded, versioned repair of historical PRNewswire headline-fragment subjects.

PR #2357 fixed future media-lead extraction.  Rows written by the older
extractor still carry action phrases such as "EVS Launches AssureFaceMatch" in
their sole subject entity.  This tool trims only that legacy suffix inside the
stored subject.  It does not use the title-to-extractor output as a mass
rewrite: the deployed extractor itself previously had truncation regressions.

Default is a read-only plan.  A real write requires both --apply and a new
--backup path.  Before writing it makes a complete SQLite backup, verifies
quick_check on the backup, then updates only entities_json and updated_at for
each planned row in one transaction with optimistic rowcount matching.
Titles, event ids, evidence, first_detected_at, status and content_signature
are not changed.  The backup is the versioned rollback/audit artifact.

Apply also refuses to create a backup unless the target volume can hold the
conservative main-database+WAL estimate while retaining a 2 GiB free-space
reserve.  Dry-run remains available under disk pressure and reports the
preflight numbers without creating the backup or its parent directory.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import shutil
import sqlite3
import sys
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve()
REPO = _HERE.parents[2] if len(_HERE.parents) > 2 else None
if REPO is not None and str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

SOURCE = "news_prnews_health"
MEDIA_CONFIDENCE = 0.30
TOKEN_RE = re.compile(r"[A-Za-z][\w&.\-'’]*")
MIN_FREE_RESERVE_BYTES = 2 * 1024 ** 3


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _connect_ro(db: Path) -> sqlite3.Connection:
    if not db.is_file():
        raise FileNotFoundError(db)
    return sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=30)


def _json_list(text: Any) -> list[Any]:
    try:
        value = json.loads(text or "[]")
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def _norm(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip().casefold()


def _extractor():
    from medradar.intelligence.events import news_rss

    required = ("_NOUN_VERB_SUBJECT_TOKENS", "_SUBJECT_INTERVENING_MODIFIERS", "_SUBJECT_PREDICATES")
    missing = [name for name in required if not hasattr(news_rss, name)]
    if missing:
        raise RuntimeError(
            "deployed news_rss lacks PR2357 boundary capability "
            f"(missing {','.join(missing)}); deploy that version before planning historic repair"
        )
    # Removed tokens must include an unambiguous predicate or an intervening
    # modifier.  This prevents a second pass from re-trimming a legitimate
    # trailing company noun such as "Provident Healthcare Partners".
    clear_stop = (set(news_rss._SUBJECT_PREDICATES) - set(news_rss._NOUN_VERB_SUBJECT_TOKENS)) | set(
        news_rss._SUBJECT_INTERVENING_MODIFIERS
    )
    return news_rss._headline_subject, clear_stop


def build_plan(db_path: str | Path) -> dict[str, Any]:
    extract, clear_stop = _extractor()
    db = Path(db_path)
    con = _connect_ro(db)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT event_id,source_id,event_type,title,entities_json,evidence_json,"
            "confidence,status,updated_at FROM intel_event WHERE source_id=? ORDER BY event_id",
            (SOURCE,),
        ).fetchall()
    finally:
        con.close()
    candidates: list[dict[str, Any]] = []
    excluded = {"shape": 0, "title_prefix": 0, "evidence": 0, "no_clear_predicate": 0}
    for row in rows:
        entities = _json_list(row["entities_json"])
        if len(entities) != 1 or not isinstance(entities[0], dict):
            excluded["shape"] += 1
            continue
        entity = entities[0]
        old = str(entity.get("name") or "")
        if (
            str(row["source_id"]) != SOURCE
            or entity.get("role") != "subject"
            or entity.get("resolved_by") != "verbatim"
            or entity.get("identifier") is not None
            or not old
            or str(entity.get("raw") or "") != old
            or float(row["confidence"] or 0) != MEDIA_CONFIDENCE
            or str(row["status"] or "") != "unknown"
        ):
            excluded["shape"] += 1
            continue
        title_norm, old_norm = _norm(row["title"]), _norm(old)
        if not old_norm or not title_norm.startswith(old_norm):
            excluded["title_prefix"] += 1
            continue
        evidence = [e for e in _json_list(row["evidence_json"]) if isinstance(e, dict)]
        quotes = [_norm(e.get("quote")) for e in evidence if _norm(e.get("quote"))]
        if not quotes or not all(old_norm in quote for quote in quotes):
            excluded["evidence"] += 1
            continue
        new = extract(old)
        new_norm = _norm(new)
        if not new_norm or new_norm == old_norm or not old_norm.startswith(new_norm) or len(new) >= len(old):
            excluded["no_clear_predicate"] += 1
            continue
        removed = old[len(new):]
        removed_tokens = {token.lower() for token in TOKEN_RE.findall(removed)}
        if not (removed_tokens & clear_stop):
            # Only an ambiguous noun/verb such as Partners was removed.
            excluded["no_clear_predicate"] += 1
            continue
        after_entities = [dict(entity)]
        after_entities[0]["name"] = new
        after_entities[0]["raw"] = new
        candidates.append({
            "event_id": str(row["event_id"]),
            "source_id": str(row["source_id"]),
            "event_type": str(row["event_type"] or ""),
            "title": str(row["title"] or ""),
            "old_subject": old,
            "new_subject": new,
            "evidence_quotes_checked": len(quotes),
            "updated_at_before": row["updated_at"],
            "entities_json_before": row["entities_json"],
            "entities_json_after": json.dumps(after_entities, ensure_ascii=False),
        })
    candidates.sort(key=lambda item: item["event_id"])
    return {
        "source": SOURCE,
        "scanned": len(rows),
        "candidates": len(candidates),
        "excluded": excluded,
        "work_remaining": bool(candidates),
        "changes": candidates,
    }


def _quick_check(path: Path) -> str:
    con = _connect_ro(path)
    try:
        return str(con.execute("PRAGMA quick_check").fetchone()[0])
    finally:
        con.close()


def _backup(db: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    src = _connect_ro(db)
    dst = sqlite3.connect(str(target))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()


def _disk_preflight(db: Path, target_parent: Path) -> dict[str, Any]:
    """Conservative capacity check before creating the rollback backup."""
    main_bytes = db.stat().st_size
    wal = Path(str(db) + "-wal")
    wal_bytes = wal.stat().st_size if wal.is_file() else 0
    estimated = main_bytes + wal_bytes
    probe = target_parent
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    available = int(shutil.disk_usage(probe).free)
    required = estimated + MIN_FREE_RESERVE_BYTES
    return {
        "target_volume_probe": str(probe),
        "source_main_bytes": main_bytes,
        "source_wal_bytes": wal_bytes,
        "estimated_backup_bytes": estimated,
        "min_free_reserve_bytes": MIN_FREE_RESERVE_BYTES,
        "available_bytes": available,
        "required_free_bytes": required,
        "sufficient": available >= required,
    }


def run(db_path: str | Path, *, apply: bool = False, backup: str | Path | None = None) -> dict[str, Any]:
    db = Path(db_path)
    if apply and backup is None:
        raise ValueError("apply requires a new --backup path")
    if backup is not None and not apply:
        raise ValueError("--backup requires --apply")
    target = Path(backup).resolve() if backup is not None else None
    if apply and target is not None and target.exists():
        raise FileExistsError(f"backup path already exists: {target}")
    plan = build_plan(db)
    space = _disk_preflight(db, target.parent if target is not None else db.parent)
    result: dict[str, Any] = {
        "mode": "apply" if apply else "dry-run",
        "db": str(db.resolve()),
        "db_written": False,
        "backup_path": None,
        "backup_quick_check": None,
        "updated_rows": 0,
        "space_preflight": space,
        **plan,
    }
    if not apply:
        return result
    if not plan["work_remaining"]:
        result["remaining_candidates"] = 0
        result["idempotent"] = True
        return result
    assert target is not None
    if not space["sufficient"]:
        raise RuntimeError(
            "insufficient free space for complete backup plus reserve: "
            f"available={space['available_bytes']} required={space['required_free_bytes']} "
            f"estimated_backup={space['estimated_backup_bytes']} reserve={space['min_free_reserve_bytes']}"
        )
    _backup(db, target)
    check = _quick_check(target)
    if check != "ok":
        raise RuntimeError(f"backup quick_check failed: {check}")
    result["backup_path"] = str(target)
    result["backup_quick_check"] = check
    now = _now()
    con = sqlite3.connect(str(db), timeout=30)
    try:
        con.execute("BEGIN IMMEDIATE")
        updated = 0
        for item in plan["changes"]:
            cur = con.execute(
                "UPDATE intel_event SET entities_json=?, updated_at=?"
                " WHERE event_id=? AND source_id=? AND title=? AND entities_json=?",
                (
                    item["entities_json_after"], now, item["event_id"], item["source_id"],
                    item["title"], item["entities_json_before"],
                ),
            )
            if int(cur.rowcount or 0) != 1:
                raise RuntimeError(f"optimistic update mismatch for {item['event_id']}")
            updated += 1
        if updated != plan["candidates"]:
            raise RuntimeError(f"updated {updated} rows, expected {plan['candidates']}")
        con.commit()
        result["updated_rows"] = updated
        result["db_written"] = True
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()
    after = build_plan(db)
    result["remaining_candidates"] = after["candidates"]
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
    except (ValueError, FileExistsError, RuntimeError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(
            f"{result['mode']}: source={result['source']} scanned={result['scanned']} candidates={result['candidates']} "
            f"db_written={result['db_written']} backup={result['backup_path'] or 'None'}"
        )
        for item in result["changes"]:
            print(f"  {item['event_id']} {item['old_subject']!r} -> {item['new_subject']!r}")
        if args.apply:
            print(
                f"updated={result['updated_rows']} remaining={result.get('remaining_candidates')} "
                f"idempotent={result.get('idempotent')} quick_check={result.get('db_quick_check')}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
