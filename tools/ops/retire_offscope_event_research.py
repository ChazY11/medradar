#!/usr/bin/env python3
"""Retire event research records whose event fails the medical-device relevance gate.

Round 7 found 49 of the 80 event_research reports generated before the gate are generic newswire noise
(news_prnews_health events with no device signal). This tool finds those event subjects, and with --apply
first writes every affected research_report and research_task row to a JSONL backup, then deletes only
kind='event' reports and kind='event_research' tasks for those subjects in one transaction. Device records
are never touched. Default is a dry-run. A deliberate retirement with a backup, not a silent cleanup."""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar.research_tasks import is_medtech_strategic_event  # noqa: E402


def find_offscope(radar_db: str) -> tuple[list[dict], list[str]]:
    con = sqlite3.connect(f"file:{radar_db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        subjects = sorted({str(r["subject"]) for r in con.execute(
            "SELECT DISTINCT subject FROM research_report WHERE kind = 'event'")})
        columns = {str(col[1]) for col in con.execute("PRAGMA table_info(intel_event)")}
        extra_select = (", importance" if "importance" in columns else ", NULL AS importance") + (
            ", extra_json" if "extra_json" in columns else ", NULL AS extra_json")
        offscope: list[dict] = []
        kept: list[str] = []
        for subject in subjects:
            event = con.execute(
                "SELECT event_id, event_type, title, summary, source_id" + extra_select +
                " FROM intel_event WHERE event_id = ?", (subject,)).fetchone()
            # Unknown event row stays (unknown is not proof of off-scope).
            if event is None or is_medtech_strategic_event(dict(event)):
                kept.append(subject)
            else:
                offscope.append({"subject": subject, "title": event["title"], "source_id": event["source_id"]})
        return offscope, kept
    finally:
        con.close()


def retire(radar_db: str, backup_dir: str, *, apply: bool = False) -> dict:
    offscope, kept = find_offscope(radar_db)
    stats: dict = {"event_subjects": len(offscope) + len(kept), "offscope": len(offscope),
                   "kept": len(kept), "reports_deleted": 0, "tasks_deleted": 0,
                   "applied": False, "backup": None, "sample": [r["subject"] for r in offscope[:10]]}
    if not offscope or not apply:
        return stats
    subjects = [r["subject"] for r in offscope]
    placeholders = ",".join("?" * len(subjects))
    con = sqlite3.connect(radar_db, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        os.makedirs(backup_dir, exist_ok=True)
        stamp = time.strftime("%Y%m%dT%H%M%S")
        backup_path = os.path.join(backup_dir, f"retire_offscope_event_research_{stamp}.jsonl")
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
    parser = argparse.ArgumentParser(prog="retire_offscope_event_research")
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--backup-dir", default="/srv/medradar/data/radar/backups")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = retire(args.radar_db, args.backup_dir, apply=args.apply)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"event_subjects {result['event_subjects']} · offscope {result['offscope']} · kept {result['kept']} · "
              f"reports_deleted {result['reports_deleted']} · tasks_deleted {result['tasks_deleted']} · "
              f"applied {result['applied']} · backup {result['backup']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
