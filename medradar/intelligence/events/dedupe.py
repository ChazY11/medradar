"""Reference-safe duplicate-event merge for intel_event canonical groups.

Phase III audit 009 (2026-12-29): 730 duplicate groups / 733 excess rows. Only
same-source, same-title groups are auto-merge candidates; cross-source/different
title groups are skipped for manual review. apply requires a new backup path.
All changes happen after the SQLite backup completes and before one commit.

Besides evidence, a merge must not leave dangling references to deleted event ids:
related-event lists, research task id/dedupe/payload/result, and research report
id/subject/task/sections are retargeted to the survivor. Survivor discovery time is
still the earliest among merged rows.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schema import canonical_event_id


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _sqlite_quick_check(path: str | Path) -> str:
    """Read-only integrity verdict for a just-created backup."""
    resolved = Path(path).resolve()
    con = sqlite3.connect(f"file:{resolved.as_posix()}?mode=ro", uri=True)
    try:
        rows = [str(row[0]) for row in con.execute("PRAGMA quick_check")]
        return "; ".join(rows) if rows else "no-result"
    finally:
        con.close()


def _norm_title(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def _columns(connection: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in connection.execute(f"PRAGMA table_info({table})")}


def _evidence_list(raw: Any) -> list[dict[str, Any]]:
    try:
        value = json.loads(raw or "[]") if isinstance(raw, str) else (raw or [])
        return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []
    except Exception:
        return []


def _related_list(raw: Any) -> list[str]:
    try:
        value = json.loads(raw or "[]") if isinstance(raw, str) else (raw or [])
        return [str(x) for x in value if isinstance(x, str)] if isinstance(value, list) else []
    except Exception:
        return []


def _merge_evidence(rows: list[sqlite3.Row]) -> str:
    out, seen = [], set()
    for row in rows:
        for item in _evidence_list(row["evidence_json"]):
            key = str(item.get("url") or json.dumps(item, sort_keys=True, ensure_ascii=False))
            if key in seen:
                continue
            seen.add(key)
            out.append(item)
    return json.dumps(out, ensure_ascii=False)


def _rewrite_text(raw: Any, replacements: dict[str, str]) -> tuple[Any, bool]:
    """Replace exact identifier strings inside stored JSON/text, longest token first."""
    if raw is None:
        return raw, False
    text = str(raw)
    out = text
    for old, new in sorted(replacements.items(), key=lambda item: len(item[0]), reverse=True):
        if old and new and old != new and old in out:
            out = out.replace(old, new)
    return out, out != text


def _unique_report_id(connection: sqlite3.Connection, preferred: str, old_report_id: str) -> str:
    if preferred == old_report_id:
        return old_report_id
    row = connection.execute("SELECT 1 FROM research_report WHERE report_id=? AND report_id<>?",
                             (preferred, old_report_id)).fetchone()
    if row is None:
        return preferred
    digest = hashlib.sha256(old_report_id.encode("utf-8")).hexdigest()[:12]
    candidate = f"{preferred}:merged-{digest}"
    suffix = 1
    while connection.execute("SELECT 1 FROM research_report WHERE report_id=?",
                             (candidate,)).fetchone() is not None:
        suffix += 1
        candidate = f"{preferred}:merged-{digest}-{suffix}"
    return candidate


def plan(connection: sqlite3.Connection, manual_resolutions: dict[str, str] | None = None) -> dict[str, Any]:
    """Read-only plan. Computes canonical from extra_json when stored value is NULL."""
    connection.row_factory = sqlite3.Row
    groups: dict[str, list[sqlite3.Row]] = defaultdict(list)
    null_keys = 0
    related_expr = "related_events_json" if "related_events_json" in _columns(connection, "intel_event") else "'[]' AS related_events_json"
    for row in connection.execute(
        "SELECT event_id,source_id,title,first_detected_at,last_verified_at,confidence,importance,"
        f"extra_json,evidence_json,canonical_event_id,{related_expr} FROM intel_event"
    ):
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
    if getattr(connection, "in_transaction", False):
        raise RuntimeError("apply requires a connection with no active transaction")
    backup.parent.mkdir(parents=True, exist_ok=True)
    p = plan_data or plan(connection)
    bconn = sqlite3.connect(backup)
    try:
        connection.backup(bconn)
    finally:
        bconn.close()
    backup_check = _sqlite_quick_check(backup)
    if backup_check != "ok":
        raise RuntimeError(f"backup quick_check failed: {backup_check}")
    now = _now()
    counts = {"backup_quick_check": backup_check,
              "merged_groups": 0, "deleted_excess_events": 0, "tasks_retargeted": 0,
              "tasks_collapsed_into_existing": 0, "reports_remapped": 0,
              "canonical_ids_filled": 0, "safe_groups": len(p["_safe"]),
              "manual_resolved_groups": len(p.get("_resolved", [])),
              "skipped_groups": len(p["manual_review_groups"]),
              "related_rows_remapped": 0, "task_payloads_remapped": 0, "task_results_remapped": 0,
              "report_ids_remapped": 0}

    event_cols = _columns(connection, "intel_event")
    task_cols = _columns(connection, "research_task")
    report_cols = _columns(connection, "research_report")
    has_related = "related_events_json" in event_cols

    # One global map means references between two separate safe groups are remapped
    # correctly in the same transaction, not only references inside one group.
    loser_to_survivor: dict[str, str] = {}
    for _key, rows in p["_safe"]:
        sid = rows[0]["event_id"]
        for loser in rows[1:]:
            loser_to_survivor[loser["event_id"]] = sid
    survivor_related: dict[str, list[str]] = {}
    if has_related:
        for _key, rows in p["_safe"]:
            sid = rows[0]["event_id"]
            merged_related: list[str] = []
            for row in rows:
                for ref in _related_list(row["related_events_json"]):
                    mapped = loser_to_survivor.get(ref, ref)
                    if mapped == sid:
                        continue
                    if mapped not in merged_related:
                        merged_related.append(mapped)
            survivor_related[sid] = merged_related

    try:
        connection.execute("BEGIN IMMEDIATE")
        for key, rows in p["_safe"]:
            survivor = rows[0]
            sid = survivor["event_id"]
            losers = rows[1:]
            merged_evidence = _merge_evidence(rows)
            firsts = [str(r["first_detected_at"]) for r in rows if r["first_detected_at"]]
            lasts = [str(r["last_verified_at"]) for r in rows if r["last_verified_at"]]
            set_parts = [
                "canonical_event_id=?", "first_detected_at=?", "last_verified_at=?",
                "confidence=MAX(COALESCE(confidence,0),?)", "importance=MAX(COALESCE(importance,0),?)",
                "evidence_json=?", "content_signature=NULL",
            ]
            params: list[Any] = [
                key, min(firsts) if firsts else survivor["first_detected_at"],
                max(lasts) if lasts else survivor["last_verified_at"],
                max(float(r["confidence"] or 0) for r in rows),
                max(float(r["importance"] or 0) for r in rows), merged_evidence,
            ]
            if has_related:
                old_related = _related_list(survivor["related_events_json"])
                new_related = survivor_related.get(sid, [])
                if new_related != old_related:
                    set_parts.append("related_events_json=?")
                    params.append(json.dumps(new_related, ensure_ascii=False))
                    counts["related_rows_remapped"] += 1
            if "updated_at" in event_cols:
                set_parts.append("updated_at=?")
                params.append(now)
            params.append(sid)
            connection.execute(f"UPDATE intel_event SET {', '.join(set_parts)} WHERE event_id=?", params)
            if not survivor["canonical_event_id"]:
                counts["canonical_ids_filled"] += 1

            for loser in losers:
                lid = loser["event_id"]
                task_select = ["task_id", "dedupe_key", "subject"]
                if "payload" in task_cols:
                    task_select.append("payload")
                if "result" in task_cols:
                    task_select.append("result")
                tasks = connection.execute(
                    f"SELECT {', '.join(task_select)} FROM research_task WHERE subject=? ORDER BY task_id", (lid,)
                ).fetchall()
                old_task_ids = [str(task["task_id"]) for task in tasks]
                task_map: dict[str, str] = {}
                retargeted: list[dict[str, Any]] = []
                first_chosen: str | None = None
                for task in tasks:
                    old_tid = str(task["task_id"])
                    new_tid = old_tid.replace(lid, sid)
                    new_key = str(task["dedupe_key"]).replace(lid, sid)
                    existing = connection.execute(
                        "SELECT task_id FROM research_task WHERE (dedupe_key=? OR task_id=?) AND task_id<>?",
                        (new_key, new_tid, old_tid),
                    ).fetchone()
                    if existing is not None:
                        chosen = str(existing["task_id"])
                        connection.execute("DELETE FROM research_task WHERE task_id=?", (old_tid,))
                        counts["tasks_collapsed_into_existing"] += 1
                    else:
                        connection.execute(
                            "UPDATE research_task SET task_id=?, dedupe_key=?, subject=?, updated_at=? WHERE task_id=?",
                            (new_tid, new_key, sid, now, old_tid),
                        )
                        chosen = new_tid
                        counts["tasks_retargeted"] += 1
                        retargeted.append(task)
                    task_map[old_tid] = chosen
                    if first_chosen is None:
                        first_chosen = chosen

                report_select = ["report_id", "task_id", "subject"]
                for optional in ("title", "sections"):
                    if optional in report_cols:
                        report_select.append(optional)
                reports: dict[str, sqlite3.Row] = {}
                for old_tid in old_task_ids:
                    for row in connection.execute(
                        f"SELECT {', '.join(report_select)} FROM research_report WHERE task_id=? ORDER BY report_id", (old_tid,)
                    ).fetchall():
                        reports[str(row["report_id"])] = row
                for row in connection.execute(
                    f"SELECT {', '.join(report_select)} FROM research_report WHERE subject=? ORDER BY report_id", (lid,)
                ).fetchall():
                    reports[str(row["report_id"])] = row

                report_id_map: dict[str, str] = {}
                for old_rid, row in reports.items():
                    old_task = str(row["task_id"]) if row["task_id"] is not None else None
                    old_subject = str(row["subject"])
                    if old_task in task_map:
                        new_task = task_map[old_task]
                    elif old_task and lid in old_task:
                        new_task = old_task.replace(lid, sid)
                    elif old_subject == lid and first_chosen is not None:
                        new_task = first_chosen
                    else:
                        new_task = old_task
                    replacements = {lid: sid}
                    if old_task and new_task and old_task != new_task:
                        replacements[old_task] = new_task
                    preferred_rid = old_rid
                    if lid in preferred_rid:
                        preferred_rid = preferred_rid.replace(lid, sid)
                    if old_task and new_task and old_task in preferred_rid:
                        preferred_rid = preferred_rid.replace(old_task, new_task)
                    new_rid = _unique_report_id(connection, preferred_rid, old_rid) if preferred_rid != old_rid else old_rid
                    set_parts_r: list[str] = []
                    params_r: list[Any] = []
                    if new_rid != old_rid:
                        set_parts_r.append("report_id=?")
                        params_r.append(new_rid)
                    if new_task != old_task:
                        set_parts_r.append("task_id=?")
                        params_r.append(new_task)
                    if old_subject != sid:
                        set_parts_r.append("subject=?")
                        params_r.append(sid)
                    if "title" in report_cols:
                        new_title, title_changed = _rewrite_text(row["title"], replacements)
                        if title_changed:
                            set_parts_r.append("title=?")
                            params_r.append(new_title)
                    if "sections" in report_cols:
                        new_sections, sections_changed = _rewrite_text(row["sections"], replacements)
                        if sections_changed:
                            set_parts_r.append("sections=?")
                            params_r.append(new_sections)
                    if set_parts_r:
                        params_r.append(old_rid)
                        connection.execute(
                            f"UPDATE research_report SET {', '.join(set_parts_r)} WHERE report_id=?", params_r
                        )
                        counts["reports_remapped"] += 1
                        if new_rid != old_rid:
                            counts["report_ids_remapped"] += 1
                            report_id_map[old_rid] = new_rid

                for task in retargeted:
                    old_tid = str(task["task_id"])
                    new_tid = task_map[old_tid]
                    replacements = {**report_id_map, lid: sid, old_tid: new_tid}
                    task_parts: list[str] = []
                    task_params: list[Any] = []
                    if "payload" in task_cols:
                        new_payload, payload_changed = _rewrite_text(task["payload"], replacements)
                        if payload_changed:
                            task_parts.append("payload=?")
                            task_params.append(new_payload)
                            counts["task_payloads_remapped"] += 1
                    if "result" in task_cols:
                        new_result, result_changed = _rewrite_text(task["result"], replacements)
                        if result_changed:
                            task_parts.append("result=?")
                            task_params.append(new_result)
                            counts["task_results_remapped"] += 1
                    if task_parts:
                        task_params.append(new_tid)
                        connection.execute(
                            f"UPDATE research_task SET {', '.join(task_parts)} WHERE task_id=?", task_params
                        )

                connection.execute("DELETE FROM intel_event WHERE event_id=?", (lid,))
                counts["deleted_excess_events"] += 1
            counts["merged_groups"] += 1

        # Other surviving events can point at a deleted row from another safe group.
        if has_related and loser_to_survivor:
            for row in connection.execute("SELECT event_id,related_events_json FROM intel_event").fetchall():
                eid = str(row["event_id"])
                if eid in loser_to_survivor or eid in survivor_related:
                    continue
                old_refs = _related_list(row["related_events_json"])
                new_refs: list[str] = []
                for ref in old_refs:
                    mapped = loser_to_survivor.get(ref, ref)
                    if mapped == eid:
                        continue
                    if mapped not in new_refs:
                        new_refs.append(mapped)
                if new_refs != old_refs:
                    related_sets = ["related_events_json=?", "content_signature=NULL"]
                    related_params: list[Any] = [json.dumps(new_refs, ensure_ascii=False)]
                    if "updated_at" in event_cols:
                        related_sets.append("updated_at=?")
                        related_params.append(now)
                    related_params.append(eid)
                    connection.execute(
                        f"UPDATE intel_event SET {', '.join(related_sets)} WHERE event_id=?", related_params
                    )
                    counts["related_rows_remapped"] += 1
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return counts
