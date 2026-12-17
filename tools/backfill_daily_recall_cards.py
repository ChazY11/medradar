"""Backfill historical daily FDA recall cards from stored observation payloads.

Run after #926/#1142: older daily JSON files still carried first_observed_at as the
published date and the event-level FDA link. This rewrites only recall items, from
radar.db payloads, and is idempotent; a .bak-atlas-backfill-recall copy is kept.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any


def _set(item: dict[str, Any], key: str, value: Any) -> bool:
    if value and item.get(key) != value:
        item[key] = value
        return True
    return False


def load_recall_payloads(db_path: Path) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT o.official_identifier, v.payload FROM observation o "
            "JOIN observation_version v ON v.version_id = o.latest_version_id "
            "WHERE o.source = 'openfda_recall'"
        ).fetchall()
    finally:
        conn.close()
    for oid, payload in rows:
        try:
            data = json.loads(payload) if isinstance(payload, str) else payload
        except Exception:  # noqa: BLE001
            continue
        if isinstance(data, dict):
            records[str(oid)] = data
    return records


def fix_item(item: dict[str, Any], records: dict[str, dict[str, Any]]) -> bool:
    if item.get("source") != "FDA 召回":
        return False
    ident = str(item.get("identifier") or "")
    if not ident.startswith("recall:"):
        return False
    data = records.get(ident.split(":", 1)[1])
    if not data:
        return False
    changed = False
    posted = str(data.get("event_date_posted") or "").strip()[:10]
    initiated = str(data.get("event_date_initiated") or "").strip()[:10]
    cfres = str(data.get("cfres_id") or "").strip()
    if posted:
        changed |= _set(item, "published_raw", posted)
        changed |= _set(item, "fda_posted_date", posted)
    if cfres:
        detail = f"https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfRes/res.cfm?id={cfres}"
        changed |= _set(item, "url", detail)
        for source in item.get("sources") or []:
            if isinstance(source, dict) and source.get("name") == "FDA 召回":
                changed |= _set(source, "url", detail)
    if initiated:
        changed |= _set(item, "firm_initiated_at", initiated)
        note = f"厂商发起：{initiated}"
        summary = str(item.get("summary") or "").strip()
        if note not in summary:
            item["summary"] = f"{summary}；{note}" if summary else note
            changed = True
    return changed


def backfill_file(path: Path, records: dict[str, dict[str, Any]], *, dry: bool = False) -> int:
    doc = json.loads(path.read_text(encoding="utf-8"))
    changed = sum(1 for item in doc.get("items") or [] if isinstance(item, dict) and fix_item(item, records))
    if changed and not dry:
        backup = path.with_suffix(path.suffix + ".bak-atlas-backfill-recall")
        if not backup.exists():
            shutil.copy2(path, backup)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        tmp.replace(path)
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(prog="backfill_daily_recall_cards")
    parser.add_argument("--daily-dir", default="/srv/medradar/data/radar/daily")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--date", default="", help="one YYYY-MM-DD; default all files")
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args()
    root = Path(args.daily_dir)
    records = load_recall_payloads(Path(args.db))
    paths = [root / f"{args.date}.json"] if args.date else sorted(root.glob("*.json"))
    total = 0
    for path in paths:
        if not path.is_file():
            continue
        changed = backfill_file(path, records, dry=args.dry)
        if changed:
            print(f"{path.name}: {changed} recall item(s) updated" + (" (dry)" if args.dry else ""))
            total += changed
    print(f"total updated: {total}" + (" (dry)" if args.dry else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
