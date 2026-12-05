#!/usr/bin/env python3
"""Do the numbers the pages read still match the numbers in the database?

Programme round 64, first round of the three-company assignment, and it found this the hard way: a bounded backfill added **4,081 trials**
(2,656 -> 6,737) and `/sources` kept showing the old figure. The page does not count; it reads materialised counts from the `store_stats` table,
which the nightly refreshes - so any write outside that pipeline leaves the site telling yesterday's truth, and nothing noticed.

This compares the materialised counts against a live count of the same tables:

    key        materialised from            live count
    trials     store_stats.trials           COUNT(DISTINCT nct_id) FROM trial
    devices    store_stats.devices          COUNT(*) FROM udi_device
    failures   store_stats.failures         COUNT(*) FROM maude_failure_index
    papers     store_stats.papers           COUNT(DISTINCT paper_id) FROM paper_term
    patents    store_stats.patents          COUNT(*) FROM bulk_patent

Two rules keep it from crying wolf:

* a small drift is normal **while the nightly is writing** - the two are read a second apart - so drift only fails when the snapshot itself is old
  (`--max-age-hours`, default 6) or the difference is large (`--tolerance`, default 0.5%);
* the age is always printed, because "0 drift on a snapshot from eight days ago" is not reassurance.

    python3 tools/stats_parity.py            # exit 0 agree / 1 disagree / 3 cannot read
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = "/srv/medradar/reference_slim.db"

#: materialised key -> (live SQL, what the number means)
CHECKS: dict[str, tuple[str, str]] = {
    "trials": ("SELECT COUNT(DISTINCT nct_id) FROM trial", "不同的试验（NCT）"),
    "devices": ("SELECT COUNT(*) FROM udi_device", "UDI 器械行"),
    "failures": ("SELECT COUNT(*) FROM maude_failure_index", "失效记录"),
    "papers": ("SELECT COUNT(DISTINCT paper_id) FROM paper_term", "论文"),
    "patents": ("SELECT COUNT(*) FROM bulk_patent", "专利"),
}


def _materialised(conn: sqlite3.Connection) -> tuple[dict[str, int], str]:
    values: dict[str, int] = {}
    updated = ""
    try:
        rows = conn.execute("SELECT key, value, updated_at FROM store_stats").fetchall()
    except sqlite3.Error:
        return {}, ""
    for key, value, stamp in rows:
        try:
            values[str(key)] = int(value)
        except (TypeError, ValueError):
            continue
        if stamp and str(stamp) > updated:
            updated = str(stamp)
    return values, updated


def audit(path: str, *, tolerance: float = 0.005, max_age_hours: float = 6.0) -> dict:
    target = Path(path)
    if not target.is_file():
        return {"verdict": "unknown", "reason": f"找不到库 {path}", "rows": []}
    try:
        conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
    except sqlite3.Error as error:
        return {"verdict": "unknown", "reason": f"打不开库（{type(error).__name__}）", "rows": []}

    with conn:
        materialised, updated = _materialised(conn)
        if not materialised:
            return {"verdict": "unknown", "reason": "库里没有 store_stats 表——物化计数从未跑过", "rows": []}
        rows = []
        for key, (sql, meaning) in CHECKS.items():
            if key not in materialised:
                continue
            try:
                live = int(conn.execute(sql).fetchone()[0] or 0)
            except sqlite3.Error as error:
                rows.append({"key": key, "meaning": meaning, "snapshot": materialised[key], "live": None,
                             "why": f"读不出来（{type(error).__name__}）"})
                continue
            rows.append({"key": key, "meaning": meaning, "snapshot": materialised[key], "live": live})

    age_hours = None
    if updated:
        try:
            when = datetime.fromisoformat(updated.replace("Z", "+00:00"))
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone.utc)
            age_hours = round((datetime.now(timezone.utc) - when).total_seconds() / 3600.0, 1)
        except ValueError:
            age_hours = None

    bad = []
    for row in rows:
        if row.get("live") is None:
            bad.append(row)
            continue
        drift = row["live"] - row["snapshot"]
        row["drift"] = drift
        biggest = max(row["snapshot"], row["live"]) or 1
        row["ratio"] = abs(drift) / biggest
        if drift and (row["ratio"] > tolerance or (age_hours is None or age_hours > max_age_hours)):
            bad.append(row)

    verdict = "fail" if bad else "pass"
    summary = (f"{len(rows)} 项计数，快照 {updated or '时间未记'}"
               + (f"（{age_hours} 小时前）" if age_hours is not None else "")
               + (f" · {len(bad)} 项与库不符" if bad else " · 与库一致"))
    return {"verdict": verdict, "rows": rows, "bad": bad, "age_hours": age_hours,
            "updated_at": updated, "summary": summary}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="stats_parity", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=os.environ.get("MEDRADAR_REFERENCE_DB") or DEFAULT_DB)
    parser.add_argument("--tolerance", type=float, default=0.005)
    parser.add_argument("--max-age-hours", type=float, default=6.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    result = audit(args.db, tolerance=args.tolerance, max_age_hours=args.max_age_hours)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        if result["verdict"] == "unknown":
            print(f"  说不了：{result['reason']}")
            return 3
        print(f"  {result['summary']}")
        for row in result.get("bad", []):
            live = row.get("live")
            print(f"    {row['key']}（{row['meaning']}）：页面读 {row['snapshot']:,} · 库 {live if live is None else f'{live:,}'}"
                  + (f" · 差 {row['drift']:,}" if live is not None else f" · {row.get('why','')}"))
        if result.get("bad"):
            print("    跑 tools/store_stats.py --refresh 让页面读到的数与库一致")
    return 0 if result["verdict"] == "pass" else (1 if result["verdict"] == "fail" else 3)


if __name__ == "__main__":
    sys.exit(main())
