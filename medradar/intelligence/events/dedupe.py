"""Reference-safe duplicate-event merge for intel_event canonical groups.

Phase III audit 009 (2026-12-29): 730 duplicate groups / 733 excess rows. Only
same-source, same-title groups are auto-merge candidates; cross-source/different
title groups are skipped for manual review. apply requires a new backup path.
All changes happen after the SQLite backup completes and before one commit.
"""
from __future__ import annotations
import json, re, sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from .schema import canonical_event_id

def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def _norm_title(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()

def _evidence_list(raw: Any) -> list[dict[str, Any]]:
    try:
        value = json.loads(raw or "[]") if isinstance(raw, str) else (raw or [])
        return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []
    except Exception:
        return []

def _merge_evidence(rows: list[sqlite3.Row]) -> str:
    out, seen = [], set()
    for row in rows:
        for item in _evidence_list(row["evidence_json"]):
            key = str(item.get("url") or json.dumps(item, sort_keys=True, ensure_ascii=False))
            if key in seen:
                continue
            seen.add(key); out.append(item)
    return json.dumps(out, ensure_ascii=False)

def plan(connection: sqlite3.Connection, manual_resolutions: dict[str, str] | None = None) -> dict[str, Any]:
    """Read-only plan. Computes canonical from extra_json when stored value is NULL."""
    connection.row_factory = sqlite3.Row
    groups: dict[str, list[sqlite3.Row]] = defaultdict(list)
    null_keys = 0
    for row in connection.execute(
        "SELECT event_id,source_id,title,first_detected_at,last_verified_at,confidence,importance,"
        " extra_json,evidence_json,canonical_event_id FROM intel_event"):
        key = row["canonical_event_id"]
        if not key:
            try:
                extra = json.loads(row["extra_json"] or "{}")
            except Exception:
                extra = {}
            key = canonical_event_id(extra)
        if key:
            groups[key].append(row)
        else:
            null_keys += 1
    safe, review, resolved = [], [], []
    manual = {str(k): str(v) for k, v in (manual_resolutions or {}).items()}
    for key, rows in groups.items():
        if len(rows) < 2:
            continue
        sources = {r["source_id"] for r in rows}
        titles = {_norm_title(r["title"]) for r in rows}
        ordered = sorted(rows, key=lambda r: (str(r["first_detected_at"] or ""), r["event_id"]))
        if len(sources) == 1 and len(titles) == 1:
            safe.append((key, ordered))
        elif key in manual and manual[key] in {r["event_id"] for r in ordered}:
            # Human review explicitly chose the authoritative/most complete row. It becomes the
            # survivor content; first_detected_at is still min() over every merged row below.
            chosen = next(r for r in ordered if r["event_id"] == manual[key])
            safe.append((key, [chosen] + [r for r in ordered if r["event_id"] != chosen["event_id"]]))
            resolved.append({"canonical_key": key, "chosen_event_id": chosen["event_id"]})
        else:
            review.append({"canonical_key": key, "sources": sorted(sources), "distinct_titles": len(titles),
                           "event_ids": [r["event_id"] for r in ordered]})
    return {"canonical_groups": sum(1 for rows in groups.values() if rows), "null_canonical_rows": null_keys,
            "safe_groups": len(safe), "safe_excess_rows": sum(len(rows)-1 for _, rows in safe),
            "manual_resolved_groups": len(resolved), "manual_review_groups": review,
            "_resolved": resolved, "_safe": safe}

def apply_plan(connection: sqlite3.Connection, *, plan_data: dict[str, Any] | None = None,
               backup_path: str | Path | None = None) -> dict[str, Any]:
    """Create a new SQLite backup, then merge safe groups and retarget references in one transaction."""
    if backup_path is None:
        raise ValueError("apply requires an explicit new backup_path")
    backup = Path(backup_path)
    if backup.exists():
        raise FileExistsError(f"backup path already exists: {backup}")
    backup.parent.mkdir(parents=True, exist_ok=True)
    p = plan_data or plan(connection)
    bconn = sqlite3.connect(backup)
    try:
        connection.backup(bconn)
    finally:
        bconn.close()
    now = _now()
    counts = {"merged_groups": 0, "deleted_excess_events": 0, "tasks_retargeted": 0,
              "tasks_collapsed_into_existing": 0, "reports_remapped": 0,
              "canonical_ids_filled": 0, "safe_groups": len(p["_safe"]), "manual_resolved_groups": len(p.get("_resolved", [])),
              "skipped_groups": len(p["manual_review_groups"])}
    try:
        for key, rows in p["_safe"]:
            survivor = rows[0]; sid = survivor["event_id"]; losers = rows[1:]
            merged_evidence = _merge_evidence(rows)
            firsts = [str(r["first_detected_at"]) for r in rows if r["first_detected_at"]]
            lasts = [str(r["last_verified_at"]) for r in rows if r["last_verified_at"]]
            connection.execute(
                "UPDATE intel_event SET canonical_event_id=?, first_detected_at=?, last_verified_at=?,"
                " confidence=MAX(COALESCE(confidence,0),?), importance=MAX(COALESCE(importance,0),?),"
                " evidence_json=?, content_signature=NULL WHERE event_id=?",
                (key, min(firsts) if firsts else survivor["first_detected_at"], max(lasts) if lasts else survivor["last_verified_at"],
                 max(float(r["confidence"] or 0) for r in rows), max(float(r["importance"] or 0) for r in rows),
                 merged_evidence, sid))
            if not survivor["canonical_event_id"]:
                counts["canonical_ids_filled"] += 1
            for loser in losers:
                lid = loser["event_id"]
                tasks = connection.execute("SELECT task_id,dedupe_key FROM research_task WHERE subject=?", (lid,)).fetchall()
                for task in tasks:
                    old_tid = task["task_id"]; new_tid = old_tid.replace(lid, sid)
                    new_key = task["dedupe_key"].replace(lid, sid)
                    existing = connection.execute("SELECT task_id FROM research_task WHERE (dedupe_key=? OR task_id=?) AND task_id<>?", (new_key, new_tid, old_tid)).fetchone()
                    nrows = connection.execute("SELECT COUNT(*) FROM research_report WHERE task_id=? OR subject=?", (old_tid, lid)).fetchone()[0]
                    if existing is not None:
                        chosen = existing["task_id"]
                        connection.execute("DELETE FROM research_task WHERE task_id=?", (old_tid,))
                        counts["tasks_collapsed_into_existing"] += 1
                    else:
                        connection.execute("UPDATE research_task SET task_id=?, dedupe_key=?, subject=?, updated_at=? WHERE task_id=?", (new_tid, new_key, sid, now, old_tid))
                        chosen = new_tid
                        counts["tasks_retargeted"] += 1
                    connection.execute("UPDATE research_report SET task_id=?, subject=? WHERE task_id=? OR subject=?", (chosen, sid, old_tid, lid))
                    counts["reports_remapped"] += int(nrows)
                # reports already attached to a surviving task but still carrying a stale subject
                remaining = connection.execute("SELECT COUNT(*) FROM research_report WHERE subject=?", (lid,)).fetchone()[0]
                if remaining:
                    connection.execute("UPDATE research_report SET subject=? WHERE subject=?", (sid, lid))
                    counts["reports_remapped"] += int(remaining)
                connection.execute("DELETE FROM intel_event WHERE event_id=?", (lid,))
                counts["deleted_excess_events"] += 1
            counts["merged_groups"] += 1
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return counts
