"""Pre-aggregate the per-product-code numbers that /code needs, so the page reads one row instead of scanning 5.2M.

Round 180. `udi_device.product_codes` stores a JSON-ish list (`["NKB", "HWE"]`), which cannot be indexed for a substring search, so every
`/code` view scanned 5,258,159 rows three times: measured on the box, devices 5.5 s + companies 6.7 s + brands 9.3 s = **26 s per view**.
A public page that takes 26 seconds is down under any traffic.

This builds one table once per night instead:

    code_stats(code, devices, companies, brands_json, built_at)

`brands_json` keeps the top 12 brands by device count, minus the junk spellings that are not names (NA / N/A / N.A. - 181,161 rows).

    python tools/build_code_stats.py                     # build into the reference database
    python tools/build_code_stats.py --dry-run           # measure and print, write nothing
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

DB = "/srv/medradar/reference_slim.db"
JUNK = ("NA", "N/A", "N.A.", "", "-", "NONE", "UNKNOWN", "NULL", "NOT APPLICABLE", "NO BRAND")


def parse_codes(raw: str) -> list[str]:
    """`["NKB", "HWE"]` -> ['NKB', 'HWE']. Anything else is a real code too, so it is kept rather than dropped."""
    text = str(raw or "")
    for junk in ("[", "]", "'", '"'):
        text = text.replace(junk, " ")
    return [part.strip().upper() for part in text.replace(";", ",").split(",") if part.strip()]


def build(db: str, *, dry_run: bool = False) -> dict[str, object]:
    conn = sqlite3.connect(db, timeout=60)
    started = time.time()
    stats: dict[str, dict[str, object]] = {}
    rows = conn.execute("SELECT product_codes, company_name, brand_name FROM udi_device")
    scanned = 0
    for codes_raw, company, brand in rows:
        codes = parse_codes(codes_raw)
        if not codes:
            continue
        scanned += 1
        for code in codes:
            entry = stats.setdefault(code, {"devices": 0, "companies": set(), "brands": {},
                                            "brand_companies": {}})
            entry["devices"] = int(entry["devices"]) + 1
            if company:
                entry["companies"].add(str(company))  # type: ignore[union-attr]
            name = str(brand or "").strip()
            if name and name.upper() not in JUNK:
                brands = entry["brands"]
                brands[name] = int(brands.get(name, 0)) + 1  # type: ignore[index]
                # Round 676. **A brand list without companies leaves the reader doing a second search.**
                #
                # `/code?code=DRA` prints `Livewire™ 39` and stops. A reader deciding who competes in steerable
                # sheaths has to know that name belongs to St. Jude Medical, and nothing on the page says so —
                # measured 2026-12-10, `udi_device` has it in the adjacent column and the partition takes the same
                # pass. Grouping it at read time costs 8.1 s over 5.2 M rows, so it belongs in this snapshot.
                #
                # A brand can appear under more than one company (spelling variants, acquisitions). Keep the one
                # that holds the most devices for that brand rather than the first seen, so the answer is stable
                # across rebuilds instead of depending on row order.
                if company:
                    owners = entry["brand_companies"]
                    slot = owners.setdefault(name, {})
                    slot[str(company)] = int(slot.get(str(company), 0)) + 1  # type: ignore[union-attr]
    build_seconds = round(time.time() - started, 1)

    payload = []
    for code, entry in stats.items():
        brands = sorted(entry["brands"].items(), key=lambda kv: -kv[1])[:12]  # type: ignore[union-attr]
        # Round 676: attach the dominant company per brand, choosing the owner with the most devices for that
        # brand. Brands absent from `brand_companies` (no company name on any row) get `null` rather than a guess.
        owners: dict[str, dict[str, int]] = entry.get("brand_companies") or {}  # type: ignore[assignment]
        brand_rows = []
        for b, c in brands:
            slot = owners.get(b) or {}
            owner = max(slot.items(), key=lambda kv: kv[1])[0] if slot else None
            brand_rows.append({"brand": b, "devices": c, "company": owner})
        payload.append((code, int(entry["devices"]), len(entry["companies"]),  # type: ignore[arg-type]
                        json.dumps(brand_rows, ensure_ascii=False)))
    summary = {"codes": len(payload), "rows_scanned": scanned, "seconds": build_seconds, "dry_run": dry_run}
    if dry_run:
        for code, devices, companies, brands_json in payload[:5]:
            print(f"    {code}: {devices} 台 · {companies} 家 · {len(json.loads(brands_json))} 个品牌")
        return summary

    conn.execute("DROP TABLE IF EXISTS code_stats")
    conn.execute("CREATE TABLE code_stats (code TEXT PRIMARY KEY, devices INTEGER, companies INTEGER, "
                 "brands_json TEXT, built_at TEXT)")
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    conn.executemany("INSERT INTO code_stats (code, devices, companies, brands_json, built_at) "
                     "VALUES (?, ?, ?, ?, ?)", [(c, d, n, bj, stamp) for c, d, n, bj in payload])
    conn.commit()
    conn.close()
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DB)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if not Path(args.db).exists():
        print(f"  找不到数据库 {args.db}——不是「没有产品码」")
        return 3
    summary = build(args.db, dry_run=args.dry_run)
    print(f"  扫描 {summary['rows_scanned']:,} 行 · 得到 {summary['codes']:,} 个产品码 · {summary['seconds']}s"
          + ("（未写入）" if summary["dry_run"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
