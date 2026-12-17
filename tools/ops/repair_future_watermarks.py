#!/usr/bin/env python3
"""Clamp stored coverage watermarks that claim a future date."""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
GRACE_DAYS = 1


def plan_repairs(radar: str, *, today: date | None = None) -> list[dict[str, str]]:
    """Return rows whose stored watermark is more than GRACE_DAYS ahead of UTC today."""
    day = today or datetime.now(timezone.utc).date()
    ceiling = (day + timedelta(days=GRACE_DAYS)).isoformat()
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    try:
        rows = connection.execute(
            "SELECT source_id, watermark FROM source_state ORDER BY source_id").fetchall()
    finally:
        connection.close()
    repairs: list[dict[str, str]] = []
    for source_id, watermark in rows:
        if not watermark:
            continue
        text = str(watermark)
        try:
            moment = date.fromisoformat(text)
        except ValueError:
            continue
        if moment.isoformat() > ceiling:
            repairs.append({"source_id": str(source_id), "old": text, "new": ceiling})
    return repairs


def apply_repairs(radar: str, repairs: list[dict[str, str]], *,
                  audit_path: str | Path) -> list[dict[str, str]]:
    """Apply repairs with compare-and-swap and write the rollback record first."""
    audit = Path(audit_path)
    record = {
        "radar": str(radar),
        "at": datetime.now(timezone.utc).isoformat(),
        "repairs": repairs,
        "rollback": "UPDATE source_state SET watermark=:old WHERE source_id=:source_id",
    }
    audit.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    connection = sqlite3.connect(radar, timeout=30)
    results: list[dict[str, str]] = []
    try:
        with connection:
            for item in repairs:
                cursor = connection.execute(
                    "UPDATE source_state SET watermark=?, updated_at=? "
                    "WHERE source_id=? AND watermark=?",
                    (item["new"], datetime.now(timezone.utc).isoformat(timespec="seconds"),
                     item["source_id"], item["old"]))
                results.append({**item, "status": "updated" if cursor.rowcount == 1 else "conflict"})
    finally:
        connection.close()
    record["results"] = results
    audit.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--today", help="UTC date override (YYYY-MM-DD), for tests")
    parser.add_argument("--apply", action="store_true", help="write changes (default: dry run)")
    parser.add_argument("--audit", help="where to write the rollback record when applying")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    day = date.fromisoformat(args.today) if args.today else None
    repairs = plan_repairs(args.radar, today=day)
    if args.apply and repairs:
        audit = args.audit or str(Path(args.radar).with_name(
            Path(args.radar).name + ".watermark-repair-"
            + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ".json"))
        results = apply_repairs(args.radar, repairs, audit_path=audit)
        payload = {"applied": True, "audit": audit, "results": results}
    else:
        payload = {"applied": False, "repairs": repairs}
    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        for item in payload.get("results", repairs):
            status = item.get("status", "would clamp")
            print(f"{item['source_id']}: {item['old']} -> {item['new']} {status}")
        if not repairs:
            print("no future watermarks beyond the grace period")
    return 0


if __name__ == "__main__":
    sys.exit(main())
