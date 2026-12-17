#!/usr/bin/env python3
"""Retire research records for duplicate SEC-accession events (same source_id + accession).

Round 19 found two duplicate 8-K event pairs from separate extraction passes (Zimmer Biomet and ClearPoint
Neuro, one row each from 2026-12-06 and 2026-12-11). Research candidates now keep only the earliest event
per (source_id, accession); this tool finds existing duplicate-subject research rows and, with --apply,
writes a JSONL backup before deleting only kind='event' reports and kind='event_research' tasks for the
later duplicate subjects. The intel_event rows are never deleted. Default is a dry-run."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))


def duplicate_losers(radar_db: str) -> list[dict]:
    con = sqlite3.connect(f"file:{radar_db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        groups: dict[tuple[str, str], list[sqlite3.Row]] = defaultdict(list)
        for row in con.execute(
                "SELECT event_id, source_id, first_detected_at, extra_json, title FROM intel_event"
                " WHERE json_extract(extra_json, '$.accession') IS NOT NULL"):
            try:
                accession = str(json.loads(row["extra_json"] or "{}").get("accession") or "").strip()
            except (TypeError, ValueError):
                accession = ""
            if accession:
                groups[(str(row["source_id"] or ""), accession)].append(row)
        researched = {str(r[0]) for r in con.execute("SELECT DISTINCT subject FROM research_report WHERE kind = 'event'")}
        researched |= {str(r[0]) for r in con.execute("SELECT DISTINCT subject FROM research_task WHERE kind = 'event_research'")}
        losers: list[dict] = []
        for (source_id, accession), rows in groups.items():
            if len(rows) < 2:
                continue
            ordered = sorted(rows, key=lambda row: (str(row["first_detected_at"] or ""), str(row["event_id"])))
            canonical = str(ordered[0]["event_id"])
            for row in ordered[1:]:
                subject = str(row["event_id"])
                if subject in researched:
                    losers.append({"subject": subject, "canonical": canonical, "source_id": source_id,
                                   "accession": accession, "title": row["title"]})
        return losers
    finally:
        con.close()


def retire(radar_db: str, backup_dir: str, *, apply: bool = False) -> dict:
    losers = duplicate_losers(radar_db)
    stats: dict = {"duplicate_subjects": len(losers), "reports_deleted": 0, "tasks_deleted": 0,
                   "applied": False, "backup": None,
                   "sample": [{"subject": r["subject"], "canonical": r["canonical"],
                               "accession": r["accession"]} for r in losers[:10]]}
    if not losers or not apply:
        return stats
    subjects = [r["subject"] for r in losers]
    placeholders = ",".join("?" * len(subjects))
    con = sqlite3.connect(radar_db, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        os.makedirs(backup_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%S")
        backup_path = os.path.join(backup_dir, f"retire_duplicate_event_research_{stamp}.jsonl")
        reports = con.execute(
            f"SELECT * FROM research_report WHERE kind = 'event' AND subject IN ({placeholders})", subjects).fetchall()
        tasks = con.execute(
            f"SELECT * FROM research_task WHERE kind = 'event_research' AND subject IN ({placeholders})", subjects).fetchall()
        with open(backup_path, "w", encoding="utf-8") as handle:
            for row in reports:
                handle.write(json.dumps({"table": "research_report", **dict(row)}, ensure_ascii=False) + "\n")
            for row in tasks:
                handle.write(json.dumps({"table": "research_task", **dict(row)}, ensure_ascii=False) + "\n")
        with con:
            stats["reports_deleted"] = con.execute(
                f"DELETE FROM research_report WHERE kind = 'event' AND subject IN ({placeholders})", subjects).rowcount
            stats["tasks_deleted"] = con.execute(
                f"DELETE FROM research_task WHERE kind = 'event_research' AND subject IN ({placeholders})", subjects).rowcount
        stats["backup"] = backup_path
        stats["applied"] = True
    finally:
        con.close()
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="retire_duplicate_event_research")
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--backup-dir", default="/srv/medradar/data/radar/backups")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = retire(args.radar_db, args.backup_dir, apply=args.apply)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"duplicate_subjects {result['duplicate_subjects']} · reports_deleted {result['reports_deleted']} · "
              f"tasks_deleted {result['tasks_deleted']} · applied {result['applied']} · backup {result['backup']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
