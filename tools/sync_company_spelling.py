#!/usr/bin/env python3
"""Record the company spellings that appear in `udi_device` but not in `udi_company`.

Round 25 of the programme. The device search used to end with `company_name LIKE '%x%'` **on the 5.26 M-row device table**, a scan of about
700 ms per miss, and the budgeted-scan machinery existed largely to stop that scan from costing seconds. Measured: of the 12,392 distinct company
names in `udi_device`, **only 4 are missing from `udi_company`** (12,537 rows):

    'Arkray USA, Inc.'          196 devices  duns=008171162
    'EBNER MEDICAL, LLC'       1058 devices  duns=106135367
    'MLM Biologics, Inc.'        35 devices  duns=012813746
    'Overture Resurfacing Inc'  102 devices  duns=119105665

They are not unknown companies - they are **alternate spellings of labelers already present** (inserting them collided on `labeler_duns`). So the
scan was paying 700 ms per query to buy 1,391 devices under four spellings.

This tool keeps a table of exactly those spellings, which the search consults first (4 rows, microseconds). With it in place the device-table
scan can be dropped without losing a single row - which is the point: the cheaper path had to be *proven* equal, not assumed.

    python3 tools/sync_company_spelling.py            # rebuild the table
    python3 tools/sync_company_spelling.py --json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from typing import Any

DEFAULT_DB = "/srv/medradar/reference_slim.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS company_spelling (
    company_name TEXT PRIMARY KEY,
    labeler_duns TEXT NOT NULL
);
"""

#: Case-insensitive on purpose, and compared **in Python**. The first version asked SQLite with
#: `NOT EXISTS (SELECT 1 FROM udi_company u WHERE u.company_name = d.company_name COLLATE NOCASE)`, which is 12,392 distinct names against
#: 12,537 rows with no index to help: it did not finish in ten minutes. Loading two sets and folding case is the same answer in a second, and
#: SQLite's `LIKE` folds case for ASCII anyway, so `EBNER MEDICAL, LLC` is already answered by `Ebner Medical, LLC` - counting those as gaps would
#: fill the table with rows that buy nothing (measured: **exact** difference 4, case-insensitive difference **1**).

_BY_DUNS = "SELECT company_name, labeler_duns FROM udi_device WHERE company_name IS NOT NULL AND company_name <> ''"
_KNOWN = "SELECT company_name FROM udi_company"


def sync(db: str = DEFAULT_DB) -> dict[str, Any]:
    connection = sqlite3.connect(db, timeout=600)
    connection.execute("PRAGMA journal_mode=WAL")
    try:
        connection.executescript(_SCHEMA)
        known = {str(row[0]).upper() for row in connection.execute(_KNOWN)}
        seen: dict[str, tuple[str, str]] = {}
        for name, duns in connection.execute(_BY_DUNS):
            text = str(name)
            if text.upper() in known:
                continue  # already answerable through udi_company, case-folded
            seen.setdefault(text.upper(), (text, str(duns)))
        rows = list(seen.values())
        connection.execute("DELETE FROM company_spelling")
        connection.executemany("INSERT OR REPLACE INTO company_spelling(company_name, labeler_duns) VALUES (?,?)", rows)
        connection.commit()
        devices = 0
        for name, duns in rows:
            devices += int(connection.execute(
                "SELECT COUNT(*) FROM udi_device WHERE company_name = ?", (name,)).fetchone()[0])
        return {"ok": True, "spellings": len(rows), "devices": devices,
                "names": [str(name) for name, _ in rows]}
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = sync(args.db)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"  {result['spellings']} 个拼写 · 覆盖 {result['devices']} 台设备")
        for name in result["names"]:
            print(f"    {name}")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
