#!/usr/bin/env python3
"""Read-only audit of repeated field-notice rows and their latency sensitivity.

The official latency instrument remains unchanged.  This tool separately reports
what happens if rows sharing the same source_id + extra.notice_id are counted as
one logical notice.  It never merges, deletes, assigns canonical ids or edits
the database.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from medradar.intelligence.events.window import phase_for_event
from medradar.radar import latency

SCHEMA_ID = "medradar.audit.field_notice_duplicates.v0_1"


def _notice_id(raw: object) -> str:
    try:
        extra = json.loads(str(raw or "{}"))
    except (TypeError, ValueError):
        return ""
    return str(extra.get("notice_id") or "").strip() if isinstance(extra, dict) else ""


def _latency_hours(row: sqlite3.Row, offsets: dict[str, int]) -> float | None:
    hours = latency._hours(row["source_published_at"] or row["event_date"], row["first_detected_at"])
    if hours is None:
        return None
    if hours < 0:
        offset = offsets.get(str(row["source_id"]))
        if offset and hours + float(offset) >= 0:
            hours += float(offset)
        elif (str(row["source_id"]) == "usaspending_procurement"
              and latency._fpds_last_modified_lower_bound(row["extra_json"])):
            return None
        else:
            return None
    return round(hours, 2)


def audit(db: str | Path) -> dict[str, Any]:
    path = Path(db).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=15)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT event_id,source_id,title,source_published_at,event_date,first_detected_at,"
            "discovery_phase,canonical_event_id,extra_json FROM intel_event ORDER BY event_id"
        ).fetchall()
    finally:
        con.close()

    groups: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
    notice_rows: Counter[str] = Counter()
    for row in rows:
        notice_id = _notice_id(row["extra_json"])
        if notice_id:
            groups[(str(row["source_id"]), notice_id)].append(row)
            notice_rows[str(row["source_id"])] += 1
    duplicate_groups = []
    keep: set[str] = {str(row["event_id"]) for row in rows if not _notice_id(row["extra_json"])}
    by_source: Counter[str] = Counter()
    duplicate_phase: Counter[str] = Counter()
    for (source_id, notice_id), members in sorted(groups.items()):
        ordered = sorted(members, key=lambda row: (str(row["first_detected_at"] or ""), str(row["event_id"])))
        representative = ordered[0]
        keep.add(str(representative["event_id"]))
        if len(ordered) == 1:
            continue
        extra = len(ordered) - 1
        by_source[source_id] += 1
        duplicate_phase.update(str(row["discovery_phase"] or "") for row in ordered)
        duplicate_groups.append({
            "source_id": source_id, "notice_id": notice_id,
            "event_ids": [str(row["event_id"]) for row in ordered],
            "representative_event_id": str(representative["event_id"]),
            "title": str(representative["title"] or ""),
            "first_detected_at": [str(row["first_detected_at"] or "") for row in ordered],
            "different_first_detected_at": len({str(row["first_detected_at"] or "") for row in ordered}) > 1,
            "canonical_event_ids": [row["canonical_event_id"] for row in ordered],
            "all_same_title": len({str(row["title"] or "") for row in ordered}) == 1,
            "extra_rows": extra,
        })

    offsets = latency._declared_offsets()
    raw_live: dict[str, tuple[float, str]] = {}
    for row in rows:
        hours = _latency_hours(row, offsets)
        if hours is not None and phase_for_event(str(row["source_id"]), hours) == "live":
            raw_live[str(row["event_id"])] = (hours, str(row["source_id"]))
    deduped = [value for event_id, value in raw_live.items() if event_id in keep]
    raw_hits = sum(hours <= 24.0 for hours, _ in raw_live.values())
    deduped_hits = sum(hours <= 24.0 for hours, _ in deduped)

    def view(hits: int, total: int) -> dict[str, Any]:
        needed = (95 * total + 99) // 100 if total else 0
        return {
            "live": total, "within_24h": hits, "over_24h": total - hits,
            "percent": round(100.0 * hits / total, 2) if total else None,
            "hits_needed_for_95_percent": needed,
            "additional_hits_needed": max(0, needed - hits),
            "target_95_met": bool(total and hits * 100 >= 95 * total),
        }

    official = latency.summary(path)
    raw_view = view(raw_hits, len(raw_live))
    raw_view["matches_latency_summary"] = (
        official.get("live") == raw_view["live"]
        and official.get("live_within_24h") == raw_view["within_24h"]
        and official.get("live_over_24h") == raw_view["over_24h"]
    )
    logical_view = view(deduped_hits, len(deduped))
    duplicate_rows = [row for members in groups.values() if len(members) > 1 for row in members]
    return {
        "schema": SCHEMA_ID, "mode": "read-only", "db": str(path), "db_written": False,
        "intel_event_rows": len(rows), "rows_with_notice_id": sum(notice_rows.values()),
        "unique_notice_keys": len(groups), "duplicate_groups": len(duplicate_groups),
        "extra_rows": sum(group["extra_rows"] for group in duplicate_groups),
        "by_source": dict(sorted(by_source.items())),
        "rows_with_notice_id_by_source": dict(sorted(notice_rows.items())),
        "duplicate_row_phases": dict(sorted(duplicate_phase.items())),
        "groups_without_any_canonical_link": sum(
            not any(row["canonical_event_id"] for row in members)
            for members in groups.values() if len(members) > 1),
        "groups_with_some_canonical_link": sum(
            any(row["canonical_event_id"] for row in members)
            for members in groups.values() if len(members) > 1),
        "duplicate_rows_different_first_detected": sum(g["different_first_detected_at"] for g in duplicate_groups),
        "duplicate_row_first_detected_range": (
            [min(str(r["first_detected_at"] or "") for r in duplicate_rows),
             max(str(r["first_detected_at"] or "") for r in duplicate_rows)] if duplicate_rows else []),
        "latency_raw_official": raw_view,
        "latency_logical_notice": logical_view,
        "removed_by_logical_dedupe": {
            "live_rows": raw_view["live"] - logical_view["live"],
            "within_24h_rows": raw_view["within_24h"] - logical_view["within_24h"],
            "over_24h_rows": raw_view["over_24h"] - logical_view["over_24h"],
        },
        "groups": duplicate_groups,
        "boundary": "Audit only. Raw metrics remain official; logical view is a sensitivity analysis. No merge, delete, canonical assignment or production write.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="audit_field_notice_duplicates", description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = audit(args.db)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        raw = result["latency_raw_official"]; logical = result["latency_logical_notice"]
        print(f"read-only rows={result['intel_event_rows']} notice_rows={result['rows_with_notice_id']} "
              f"duplicate_groups={result['duplicate_groups']} extra_rows={result['extra_rows']}")
        print(f"raw live={raw['live']} within24h={raw['within_24h']} ({raw['percent']}%)")
        print(f"logical live={logical['live']} within24h={logical['within_24h']} ({logical['percent']}%)")
        for group in result["groups"]:
            print(f"  {group['source_id']} {group['notice_id']} representative={group['representative_event_id']} rows={group['event_ids']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
