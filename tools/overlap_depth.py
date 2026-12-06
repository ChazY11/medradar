#!/usr/bin/env python3
"""How much of the overlap matrix is substance, measured in one pass.

Round 310. Round 309 shipped a 10×10 grid of "shared product codes" and stated on the page that a code shared
1-device-to-5,000 and one shared 200-to-180 score identically. That warning was written from principle; this
measures the size of the problem.

One pass over `udi_device` (5,258,159 rows, **18 s**), keeping only rows whose `labeler_duns` belongs to one of
the ten, parsing `product_codes` (a JSON array) and counting devices per (code, group).

Measured 2026-12-05:

    1,828 codes carry at least one device from the ten
      279 of them carry three or more groups          <- what the matrix counts
      ≥2 groups with ≥1   devices   279   (100%)
      ≥2 groups with ≥5   devices   246   ( 88%)
      ≥2 groups with ≥10  devices   208   ( 75%)
      ≥2 groups with ≥50  devices   122   ( 44%)
      ≥2 groups with ≥100 devices    96   ( 34%)

**The answer corrects the suspicion that produced the warning.** 279 is not a hollow number: 208 of those codes
have two groups holding at least ten devices each, and 96 have two groups holding a hundred each. So the matrix
is measuring something, and the shape of what it measures is: breadth everywhere, substance in about a third.

**It is still not a competition measure.** Per-code shares among the ten are small even where they lead -
measured on LLZ (5,635 devices in the whole table): 捷迈邦美 310 (5.5%), GE 医疗 203 (3.6%), 西门子医疗 198
(3.5%), 美敦力 64 (1.1%), 波士顿科学 1 (0.02%). The category is held by specialists - MAZOR ROBOTICS 532,
BIOMET MICROFIXATION 297 - not by these ten.

The threshold table is what should sit beside the grid, because it converts "279 shared" into "96 worth a second
look". It is **not** in the request path: 18 s is too slow to serve, so it belongs in a precomputed snapshot the
way `/map` uses `map_page.json`.

Exit codes: 0 measured, 1 could not measure, 3 cannot say (a column or table is missing).
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict

#: Device-count thresholds at which a code stops being a formality. The first is what the grid already counts;
#: the rest say how much of that count survives.
THRESHOLDS: tuple[int, ...] = (1, 5, 10, 50, 100)


def _duns_by_group(conn: sqlite3.Connection, groups_module) -> dict[str, str]:
    """`labeler_duns -> group label`, using the patterns `groups.py` owns rather than a copy of them."""
    out: dict[str, str] = {}
    for group in groups_module.GROUPS:
        pattern = " OR ".join("UPPER(company_name) LIKE ?" for _ in group.entity_patterns)
        sql = f"SELECT labeler_duns, company_name FROM udi_company WHERE {pattern}"
        try:
            rows = conn.execute(sql, group.entity_patterns).fetchall()
        except sqlite3.Error:
            continue
        excludes = [p.strip("%").upper() for p in (group.entity_excludes or ())]
        for duns, name in rows:
            upper = (name or "").upper()
            if excludes and any(token in upper for token in excludes):
                continue
            out[str(duns)] = group.label
    return out


def measure(conn: sqlite3.Connection, groups_module) -> dict:
    duns2group = _duns_by_group(conn, groups_module)
    per_code: dict[str, Counter] = defaultdict(Counter)
    scanned = 0
    for duns, codes in conn.execute(
            "SELECT labeler_duns, product_codes FROM udi_device "
            "WHERE product_codes IS NOT NULL AND product_codes <> ''"):
        scanned += 1
        label = duns2group.get(str(duns))
        if not label:
            continue
        try:
            parsed = json.loads(codes)
        except (TypeError, ValueError):
            continue
        for code in parsed:
            per_code[str(code)][label] += 1
    multi = {code: counts for code, counts in per_code.items() if len(counts) >= 3}
    table = []
    for threshold in THRESHOLDS:
        strong = sum(1 for counts in multi.values()
                     if sum(1 for n in counts.values() if n >= threshold) >= 2)
        table.append({"threshold": threshold, "codes": strong})
    return {
        "devices_scanned": scanned,
        "duns_mapped": len(duns2group),
        "codes_touched": len(per_code),
        "multi_party": len(multi),
        "thresholds": table,
        "widest": sorted(
            ({"code": code, "groups": len(counts), "devices": dict(counts)}
             for code, counts in multi.items()),
            key=lambda item: (-item["groups"], item["code"]))[:20],
    }


def main() -> int:
    import argparse as _argparse

    parser = _argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--json", action="store_true", help="print the whole result as JSON")
    args = parser.parse_args()

    root = __file__.rsplit("/tools/", 1)[0]
    if root not in sys.path:
        sys.path.insert(0, root)
    try:
        from medradar.radar import groups as groups_module
    except Exception as error:  # noqa: BLE001
        print(f"cannot say: medradar.radar.groups did not import ({error})", file=sys.stderr)
        return 3

    try:
        conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    except sqlite3.Error as error:
        print(f"cannot say: {args.db} did not open ({error})", file=sys.stderr)
        return 3
    try:
        result = measure(conn, groups_module)
    except sqlite3.Error as error:
        print(f"cannot say: {error}", file=sys.stderr)
        return 3
    finally:
        conn.close()

    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(f"  devices scanned      : {result['devices_scanned']:,}")
    print(f"  DUNS mapped to a group: {result['duns_mapped']}")
    print(f"  codes touched by the ten: {result['codes_touched']:,}")
    print(f"  3+ groups             : {result['multi_party']:,}")
    for row in result["thresholds"]:
        share = 100.0 * row["codes"] / result["multi_party"] if result["multi_party"] else 0
        print(f"    ≥2 groups with ≥{row['threshold']:<4} devices : {row['codes']:4}  ({share:.0f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
