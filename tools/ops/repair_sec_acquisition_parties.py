#!/usr/bin/env python3
"""Guarded, versioned repair of historical SEC acquisition party names.

PR #2360 fixed future acquisition extraction for accounting prose and dangling
target phrases.  Older production rows still contain examples such as
"pursuant acquired Butterfly Network" or "Zomedica Inc acquired all", although
the stored sentence names Longview and Qorvo Biotechnologies.  This tool does
not rebuild events from a live filing or invent a filer.  It replays the
deployed extractor only on each row's already-stored summary.

A row is repairable only when that replay yields one unique semantic event
(duplicate regex matches for the same parties collapse), its date and status
match the stored row, at least one party name stays unchanged, every changed
party name occurs verbatim in the stored summary, and at least one stored
evidence quote supports that summary.  An unchanged normalized filer anchor
need not appear verbatim: a filing can say "the Company" while metadata already
stores the proper filer name.  Rows that no longer extract are reported for a
later retirement decision; this tool never deletes them or rewrites their status.

Default is a read-only plan.  A real write requires --apply and a new --backup
path.  It creates a complete SQLite backup, verifies quick_check, and updates
only title, entities_json and updated_at in one transaction with optimistic
rowcount matching.  Apply also requires the target volume to hold the
conservative main-database+WAL backup estimate plus a 2 GiB reserve; dry-run
remains available and reports the preflight without creating anything.
"""
from __future__ import annotations

import argparse
import copy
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

SOURCE = "sec_edgar"
EVENT_TYPE = "acquisition"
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
    # PDF/HTML extraction may preserve zero-width format characters in the
    # stored summary while the evidence quote omits them. They carry no visible
    # text; strip only format controls, then apply ordinary whitespace folding.
    cleaned = re.sub(r"[\u200b\u200c\u200d\u2060\ufeff]", "", str(text or ""))
    return re.sub(r"\s+", " ", cleaned).strip().casefold()


def _extractor():
    from medradar.intelligence.events import extract

    required = ("extract_acquisitions", "_is_non_entity_target", "_ACCOUNTING_TARGET", "_GENERIC_TARGETS")
    missing = [name for name in required if not hasattr(extract, name)]
    if missing:
        raise RuntimeError(
            "deployed extractor lacks PR2360 accounting-noise capability "
            f"(missing {','.join(missing)}); deploy that version before planning historic repair"
        )
    return extract.extract_acquisitions


def _semantic_key(event: Any) -> tuple[Any, ...]:
    return (
        event.event_date,
        event.status,
        tuple((entity.role, entity.name, entity.raw) for entity in event.entities),
    )


def _replayed_event(events: list[Any], stored_title: str) -> tuple[str, Any | None]:
    """Collapse duplicate regex matches; distinct parties/dates remain ambiguous."""
    groups: dict[tuple[Any, ...], list[Any]] = {}
    for event in events:
        groups.setdefault(_semantic_key(event), []).append(event)
    if not groups:
        return "none", None
    if len(groups) != 1:
        return "ambiguous", None
    matches = next(iter(groups.values()))
    # Two patterns can describe the same event with a slightly different title.
    # Prefer the title already stored so a no-op never becomes a rewrite.
    return "one", next((event for event in matches if event.title == stored_title), matches[0])


def _summary_supported(summary: str, evidence: list[Any]) -> bool:
    target = _norm(summary)
    if not target:
        return False
    for item in evidence:
        if not isinstance(item, dict):
            continue
        quote = _norm(item.get("quote"))
        if quote and (target in quote or quote in target):
            return True
    return False


def build_plan(db_path: str | Path) -> dict[str, Any]:
    extract = _extractor()
    db = Path(db_path)
    con = _connect_ro(db)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT event_id,event_type,status,title,summary,event_date,event_date_precision,"
            "confidence,importance,source_id,entities_json,evidence_json,source_published_at,updated_at "
            "FROM intel_event WHERE source_id=? AND event_type=? ORDER BY event_id",
            (SOURCE, EVENT_TYPE),
        ).fetchall()
    finally:
        con.close()

    candidates: list[dict[str, Any]] = []
    follow_up: list[dict[str, str]] = []
    excluded = {
        "shape": 0,
        "already_consistent": 0,
        "no_current_extraction": 0,
        "ambiguous_replay": 0,
        "date_mismatch": 0,
        "status_conflict": 0,
        "title_only_difference": 0,
        "ungrounded_party": 0,
        "evidence_mismatch": 0,
        "no_anchor_party": 0,
    }
    for row in rows:
        entities = _json_list(row["entities_json"])
        if (
            len(entities) != 2
            or not all(isinstance(item, dict) for item in entities)
            or {item.get("role") for item in entities} != {"acquirer", "target"}
            or not all(str(item.get("name") or "").strip() for item in entities)
            or not str(row["summary"] or "").strip()
            or str(row["event_type"] or "") != EVENT_TYPE
            or str(row["source_id"] or "") != SOURCE
        ):
            excluded["shape"] += 1
            continue

        old_by_role = {str(item["role"]): item for item in entities}
        evidence = [item for item in _json_list(row["evidence_json"]) if isinstance(item, dict)]
        source_type = str(evidence[0].get("source_type") or "sec_10k") if evidence else "sec_10k"
        source_url = str(evidence[0].get("url") or "") if evidence else ""
        replayed = extract(
            str(row["summary"]),
            acquirer_name=str(old_by_role["acquirer"]["name"]),
            source_url=source_url,
            source_type=source_type,
            published_at=row["source_published_at"],
        )
        replay_state, event = _replayed_event(replayed, str(row["title"] or ""))
        if replay_state == "none":
            excluded["no_current_extraction"] += 1
            follow_up.append({
                "event_id": str(row["event_id"]),
                "reason": "no_current_extraction",
                "stored_title": str(row["title"] or ""),
            })
            continue
        if replay_state == "ambiguous":
            excluded["ambiguous_replay"] += 1
            continue
        assert event is not None
        if str(event.event_date or "") != str(row["event_date"] or ""):
            excluded["date_mismatch"] += 1
            continue
        if str(event.status or "") != str(row["status"] or ""):
            excluded["status_conflict"] += 1
            continue

        new_by_role = {str(item.role): item for item in event.entities}
        if set(new_by_role) != {"acquirer", "target"}:
            excluded["shape"] += 1
            continue
        old_pairs = {role: (_norm(item.get("name")), _norm(item.get("raw"))) for role, item in old_by_role.items()}
        new_pairs = {role: (_norm(item.name), _norm(item.raw)) for role, item in new_by_role.items()}
        if old_pairs == new_pairs:
            if str(event.title or "") != str(row["title"] or ""):
                excluded["title_only_difference"] += 1
            else:
                excluded["already_consistent"] += 1
            continue
        if not any(old_by_role[role].get("name") == new_by_role[role].name for role in ("acquirer", "target")):
            excluded["no_anchor_party"] += 1
            continue
        summary_norm = _norm(row["summary"])
        changed_roles = {
            role for role in ("acquirer", "target")
            if old_pairs[role] != new_pairs[role]
        }
        if not all(_norm(new_by_role[role].name) in summary_norm for role in changed_roles):
            excluded["ungrounded_party"] += 1
            continue
        if not _summary_supported(str(row["summary"]), evidence):
            excluded["evidence_mismatch"] += 1
            continue

        after_entities: list[dict[str, Any]] = []
        for old_item in entities:
            role = str(old_item["role"])
            updated = copy.deepcopy(old_item)
            updated["name"] = new_by_role[role].name
            updated["raw"] = new_by_role[role].raw
            after_entities.append(updated)
        candidates.append({
            "event_id": str(row["event_id"]),
            "source_id": str(row["source_id"]),
            "event_type": str(row["event_type"]),
            "event_date": str(row["event_date"] or ""),
            "status": str(row["status"] or ""),
            "old_title": str(row["title"] or ""),
            "new_title": str(event.title),
            "old_entities": [
                {"name": item.get("name"), "role": item.get("role"), "raw": item.get("raw")} for item in entities
            ],
            "new_entities": [
                {"name": item.get("name"), "role": item.get("role"), "raw": item.get("raw")} for item in after_entities
            ],
            "evidence_quotes_checked": len(evidence),
            "updated_at_before": row["updated_at"],
            "title_before": row["title"],
            "title_after": event.title,
            "entities_json_before": row["entities_json"],
            "entities_json_after": json.dumps(after_entities, ensure_ascii=False),
            "summary": row["summary"],
        })

    candidates.sort(key=lambda item: item["event_id"])
    follow_up.sort(key=lambda item: item["event_id"])
    return {
        "source": SOURCE,
        "event_type": EVENT_TYPE,
        "scanned": len(rows),
        "candidates": len(candidates),
        "excluded": excluded,
        "work_remaining": bool(candidates),
        "changes": candidates,
        "follow_up_no_current_extraction": follow_up,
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
                "UPDATE intel_event SET title=?, entities_json=?, updated_at=? "
                "WHERE event_id=? AND source_id=? AND event_type=? AND status=? AND title=? "
                "AND entities_json=? AND summary=? AND event_date=?",
                (
                    item["title_after"], item["entities_json_after"], now,
                    item["event_id"], item["source_id"], item["event_type"], item["status"],
                    item["title_before"], item["entities_json_before"], item["summary"], item["event_date"],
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
            f"{result['mode']}: source={result['source']} type={result['event_type']} scanned={result['scanned']} "
            f"candidates={result['candidates']} db_written={result['db_written']} backup={result['backup_path'] or 'None'}"
        )
        for item in result["changes"]:
            print(f"  {item['event_id']} {item['old_title']!r} -> {item['new_title']!r}")
        if args.apply:
            print(
                f"updated={result['updated_rows']} remaining={result.get('remaining_candidates')} "
                f"idempotent={result.get('idempotent')} quick_check={result.get('db_quick_check')}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
