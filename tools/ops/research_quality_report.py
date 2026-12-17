#!/usr/bin/env python3
"""Print a JSON quality summary of the latest research records (all / device / event).

Reuses the same quality_summary() that powers the /research page, so the CLI and the page
cannot disagree about section coverage. Read-only; no writes."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar.research_pages import quality_summary  # noqa: E402


def event_type_counts(radar_db: str) -> dict[str, int]:
    """Latest event research subjects by underlying intel_event.event_type."""
    try:
        connection = sqlite3.connect(f"file:{radar_db}?mode=ro", uri=True, timeout=10)
    except sqlite3.Error:
        return {}
    try:
        tables = {str(row[0]) for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"research_report", "intel_event"} <= tables:
            return {}
        rows = connection.execute(
            "SELECT COALESCE(e.event_type, 'unknown') AS event_type, COUNT(DISTINCT r.subject)"
            " FROM research_report r LEFT JOIN intel_event e ON e.event_id = r.subject"
            " WHERE r.kind = 'event' AND r.generated_at = ("
            "   SELECT max(generated_at) FROM research_report s WHERE s.subject = r.subject)"
            " GROUP BY COALESCE(e.event_type, 'unknown') ORDER BY COUNT(DISTINCT r.subject) DESC").fetchall()
        return {str(row[0]): int(row[1]) for row in rows}
    except sqlite3.Error:
        return {}
    finally:
        connection.close()


def build_report(radar_db: str) -> dict:
    report = {name: quality_summary(radar_db, kind=kind)
              for name, kind in (("all", ""), ("device", "device"), ("event", "event"))}
    report["event_types"] = event_type_counts(radar_db)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="research_quality_report")
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--pretty", action="store_true")
    args = parser.parse_args(argv)
    report = build_report(args.radar_db)
    print(json.dumps(report, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
