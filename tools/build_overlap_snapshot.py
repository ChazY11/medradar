#!/usr/bin/env python3
"""Write the overlap-depth snapshot `/groups` reads.

Round 311. Round 310 measured that 208 of the 279 shared product codes carry two groups with at least ten devices
each, and 96 carry two groups with a hundred each - the number that turns 「共享 279」 into 「96 值得再看一眼」.
That measurement scans `udi_device` once in **21.8 s**, which is fine nightly and impossible per request.

So it goes the way `/map` goes: this tool writes `overlap_depth.json` beside `map_page.json`, and the page reads
it. **An absent snapshot is a state the page must state**, not something to paper over - a reader who sees no
threshold table has to know whether nothing overlaps or nobody ran the tool.

Every number in the file is the measurement plus the moment it was taken. The page prints the age, because a
nightly that has been failing for a week looks identical to a fresh one otherwise - the same reason `/map` shows
`snapshot_at` separately from `known_at`.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))


def build(*, db: str, groups_module, measure) -> dict:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        result = measure(conn, groups_module)
    finally:
        conn.close()
    result["snapshot_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    result["db"] = str(db)
    return result


def write(*, payload: dict, out: Path) -> Path:
    """Write beside the target, then rename - a half-written snapshot is worse than a stale one."""
    out.parent.mkdir(parents=True, exist_ok=True)
    temp = out.with_suffix(out.suffix + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temp, out)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--out", default="", help="defaults to <db parent>/overlap_depth.json")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    try:
        from medradar.radar import groups as groups_module
        from tools.overlap_depth import measure
    except Exception as error:  # noqa: BLE001
        print(f"cannot say: import failed ({error})", file=sys.stderr)
        return 3

    out = Path(args.out) if args.out else Path(args.db).parent / "overlap_depth.json"
    try:
        payload = build(db=args.db, groups_module=groups_module, measure=measure)
    except sqlite3.Error as error:
        print(f"cannot say: {error}", file=sys.stderr)
        return 3
    try:
        write(payload=payload, out=out)
    except OSError as error:
        print(f"cannot write {out}: {error}", file=sys.stderr)
        return 1

    if not args.quiet:
        print(f"  wrote {out} ({out.stat().st_size:,} bytes)")
        print(f"  devices scanned       : {payload['devices_scanned']:,}")
        print(f"  3+ group codes        : {payload['multi_party']:,}")
        for row in payload["thresholds"]:
            share = 100.0 * row["codes"] / payload["multi_party"] if payload["multi_party"] else 0
            print(f"    ≥2 groups with ≥{row['threshold']:<4} devices : {row['codes']:4}  ({share:.0f}%)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
