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


def _number(item: dict, key: str) -> int:
    value = item.get(key)
    if value is None:
        value = item.get(key.replace("_total", ""))
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def diff_reports(current: dict, baseline: dict) -> dict:
    """Deltas of current quality report versus a saved baseline (handles facts vs facts_total keys)."""
    out: dict = {"summary": {}, "event_types": {}, "sections": {}}
    for name in ("all", "device", "event"):
        cur = current.get(name) or {}
        base = baseline.get(name) or {}
        out["summary"][name] = {
            key + "_delta": _number(cur, key) - _number(base, key)
            for key in ("records", "facts_total", "gaps_total", "evidence_total")
        }
        if "sections" not in base:
            continue
        cur_sections = {str(s.get("id")): s for s in (cur.get("sections") or []) if isinstance(s, dict)}
        base_sections = {str(s.get("id")): s for s in (base.get("sections") or []) if isinstance(s, dict)}
        section_delta = {}
        for sid in sorted(set(cur_sections) | set(base_sections)):
            cs = cur_sections.get(sid) or {}
            bs = base_sections.get(sid) or {}
            delta = {m + "_delta": _number(cs, m) - _number(bs, m) for m in ("present", "absent", "unknown")}
            if any(delta.values()):
                section_delta[sid] = delta
        if section_delta:
            out["sections"][name] = section_delta
    cur_types = current.get("event_types") or {}
    base_types = baseline.get("event_types") or {}
    for name in sorted(set(cur_types) | set(base_types)):
        delta = _number(cur_types, name) - _number(base_types, name)
        if delta:
            out["event_types"][name] = delta
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="research_quality_report")
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--pretty", action="store_true")
    parser.add_argument("--compare", default="", help="baseline report JSON path for deltas")
    args = parser.parse_args(argv)
    report = build_report(args.radar_db)
    if args.compare:
        baseline = json.loads(Path(args.compare).read_text(encoding="utf-8"))
        report["baseline_diff"] = {"baseline": args.compare, "deltas": diff_reports(report, baseline)}
    print(json.dumps(report, ensure_ascii=False, indent=2 if args.pretty else None))
    return 0


if __name__ == "__main__":
    sys.exit(main())
