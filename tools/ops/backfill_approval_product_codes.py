#!/usr/bin/env python3
"""Backfill product_code into existing openFDA approval events' extra_json.

Round 4 (PROMETHEUS): _events_from_510k/_events_from_pma dropped product_code from the openFDA row, so all 630
approval events in production had no product_code and 364/535 research records left the failures section as
unknown. New events now keep the field; this tool repairs the existing ones from local sources first:
  * 510(k): /srv/medradar/intel/510k_index.json (records[k].product_code), then daily brief JSONs
  * PMA:   reference_slim.db pma_approval(pma_number).product_code, then daily brief JSONs
  * optional --online: openFDA API for whatever remains (rate-limited, no key)

Default is a dry-run. --apply writes only extra_json (adding product_code) and updated_at.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

SUBMISSION = re.compile(r"\b([KP]\d{6})\b")


def _load_index(path: str) -> dict[str, str]:
    try:
        data = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    records = data.get("records") if isinstance(data, dict) else None
    if not isinstance(records, dict):
        return {}
    return {str(k).upper(): str(v.get("product_code") or "").strip().upper()
            for k, v in records.items() if isinstance(v, dict) and v.get("product_code")}


def _load_daily(directory: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for path in sorted(glob.glob(os.path.join(directory, "*.json"))):
        if os.path.basename(path).startswith("_"):
            continue
        try:
            payload = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        items = payload.get("items") if isinstance(payload, dict) else payload
        for item in items if isinstance(items, list) else []:
            if not isinstance(item, dict):
                continue
            code = str(item.get("product_code") or "").strip().upper()
            if not code:
                continue
            number = str(item.get("k_number") or item.get("pma_number") or "").strip().upper()
            if number:
                out[number] = code
    return out


def _load_pma(reference: str) -> dict[str, str]:
    if not reference or not os.path.isfile(reference):
        return {}
    try:
        con = sqlite3.connect(f"file:{reference}?mode=ro", uri=True)
        rows = con.execute("SELECT pma_number, product_code FROM pma_approval").fetchall()
        con.close()
    except sqlite3.Error:
        return {}
    return {str(n).strip().upper(): str(c).strip().upper() for n, c in rows if n and c}


def _fetch_openfda(subject: str, endpoint: str, number_field: str) -> str | None:
    query = urllib.parse.urlencode({"search": f"{number_field}:{subject}", "limit": 1})
    url = f"https://api.fda.gov/device/{endpoint}.json?{query}"
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            payload = json.load(response)
    except Exception:  # noqa: BLE001 - a failed lookup is 'unresolved', not a crash
        return None
    results = payload.get("results") if isinstance(payload, dict) else None
    if not results or not isinstance(results[0], dict):
        return None
    code = str(results[0].get("product_code") or "").strip().upper()
    return code or None


def backfill(radar_db: str, *, reference: str = "", index: str = "", daily_dir: str = "",
             online: bool = False, apply: bool = False) -> dict:
    index_map = _load_index(index) if index else {}
    daily_map = _load_daily(daily_dir) if daily_dir else {}
    pma_map = _load_pma(reference) if reference else {}
    mode = "rw" if apply else "ro"
    con = sqlite3.connect(f"file:{radar_db}?mode={mode}", uri=True)
    con.row_factory = sqlite3.Row
    stats: dict[str, int] = {"events": 0, "already": 0, "from_index": 0, "from_daily": 0,
                             "from_reference": 0, "from_api": 0, "updated": 0, "unresolved": 0}
    unresolved: list[str] = []
    try:
        rows = con.execute("SELECT event_id, source_id, extra_json FROM intel_event"
                           " WHERE source_id IN ('openfda_510k','openfda_pma')").fetchall()
        for row in rows:
            stats["events"] += 1
            try:
                extra = json.loads(row["extra_json"] or "{}")
            except (TypeError, ValueError):
                extra = {}
            if not isinstance(extra, dict):
                extra = {}
            if str(extra.get("product_code") or "").strip():
                stats["already"] += 1
                continue
            subject = str(extra.get("k_number") or extra.get("pma_number") or "").strip().upper()
            if not subject:
                match = SUBMISSION.search(str(extra.get("device_name") or "") or row["event_id"])
                subject = match.group(1) if match else ""
            code = None
            if subject.startswith("K"):
                if index_map.get(subject):
                    code = index_map[subject]
                    stats["from_index"] += 1
                elif daily_map.get(subject):
                    code = daily_map[subject]
                    stats["from_daily"] += 1
            elif subject.startswith("P"):
                if pma_map.get(subject):
                    code = pma_map[subject]
                    stats["from_reference"] += 1
                elif daily_map.get(subject):
                    code = daily_map[subject]
                    stats["from_daily"] += 1
            if not code and online and subject:
                if subject.startswith("K"):
                    code = _fetch_openfda(subject, "510k", "k_number")
                elif subject.startswith("P"):
                    code = _fetch_openfda(subject, "pma", "pma_number")
                time.sleep(0.25)
                if code:
                    stats["from_api"] += 1
            # Reclassify a local hit only when no counter was incremented for it (online-only path).
            if not code:
                stats["unresolved"] += 1
                if subject and subject not in unresolved:
                    unresolved.append(subject)
                continue
            if apply:
                extra["product_code"] = code
                con.execute("UPDATE intel_event SET extra_json = ?, updated_at = datetime('now') WHERE event_id = ?",
                            (json.dumps(extra, ensure_ascii=False), row["event_id"]))
                stats["updated"] += 1
        if apply:
            con.commit()
    finally:
        con.close()
    stats["unresolved_subjects"] = len(unresolved)
    stats["unresolved_sample"] = unresolved[:10]
    stats["applied"] = bool(apply)
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="backfill_approval_product_codes")
    parser.add_argument("--radar-db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--reference", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--index", default="/srv/medradar/intel/510k_index.json")
    parser.add_argument("--daily-dir", default="/srv/medradar/data/radar/daily")
    parser.add_argument("--online", action="store_true", help="query openFDA for subjects still unresolved")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = backfill(args.radar_db, reference=args.reference, index=args.index,
                      daily_dir=args.daily_dir, online=args.online, apply=args.apply)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"审批事件 {result['events']} · 已有 {result['already']} · 索引 {result['from_index']} · "
              f"日报 {result['from_daily']} · 参考库 {result['from_reference']} · API {result['from_api']} · "
              f"未解决 {result['unresolved']} · 已写库 {result['updated']} · applied={result['applied']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
