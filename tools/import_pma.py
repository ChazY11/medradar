#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Backfill PMA records into the store from the full pull, once.

This is one of two write paths into `pma_approval`, and they are not alternatives:

  backfill     this tool, from a JSONL file, run when the source is added or the store rebuilt
  incremental  `tools/project_pma.py`, from whatever the ledger holds, run every cycle

Measured 2026-12-05 to show why both are needed: the ledger held 999 rows for one year, covering
**1.7% of Medtronic's rows, 0.9% of Boston Scientific's, 2.3% of Stryker's**. A page that counted
only the ledger would say Medtronic has 56 PMA numbers where the table holds 99 - an understatement
of 43 on the one number a reader is most likely to check. The backfill supplies the history the
collection loop will never re-observe, because a 2008 approval is not a thing to re-fetch; the loop
supplies the change.

Both use the same schema and the same key, so both are `INSERT OR REPLACE` and either can be run
twice without harm. The backfill file lives at `/srv/medradar/backfill/pma.jsonl` - 57,478 rows,
57,478 distinct keys, verified to rebuild the table from scratch.

What this adds
--------------
`clearance` holds 510(k) - moderate risk. PMA is the other half of the device record: implants,
pacemakers, valves, joint replacements. Measured 2026-12-05 over the full pull: **57,478 rows,
1,733 distinct PMA numbers, 813 applicants, 476 product codes, 1980-01-02 .. 2026-11-20**, of which
Medtronic has 12,971, Boston Scientific 6,813, Abbott 5,731 and Edwards 1,206 - three of those four
had no high-risk coverage at all before this.

The key is (pma_number, supplement_number), because most rows are supplements to an earlier
approval: 57,478 rows over 1,733 PMA numbers means an average of 33 rows per approval once the
history is counted. Keying on pma_number alone would collapse that history and lose the only
evidence of what changed after approval - which is the interesting part.

    python3 tools/import_pma.py --db reference.db --source pma.jsonl
    python3 tools/import_pma.py --db reference.db --source pma.jsonl --dry-run

Exit codes: 0 imported, 1 rejected rows, 2 usage or input error.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS pma_approval (
    pma_number        TEXT NOT NULL,
    supplement_number TEXT NOT NULL DEFAULT '',
    applicant         TEXT,
    trade_name        TEXT,
    generic_name      TEXT,
    product_code      TEXT,
    decision_date     TEXT,
    date_received     TEXT,
    decision_code     TEXT,
    supplement_type   TEXT,
    supplement_reason TEXT,
    advisory_committee TEXT,
    city              TEXT,
    state             TEXT,
    device_class      TEXT,
    regulation_number TEXT,
    source_url        TEXT NOT NULL,
    source_field      TEXT,
    fetched_at        TEXT,
    imported_at       TEXT NOT NULL,
    PRIMARY KEY (pma_number, supplement_number)
);
CREATE INDEX IF NOT EXISTS idx_pma_applicant   ON pma_approval(applicant);
CREATE INDEX IF NOT EXISTS idx_pma_product_code ON pma_approval(product_code);
CREATE INDEX IF NOT EXISTS idx_pma_decision    ON pma_approval(decision_date);
CREATE INDEX IF NOT EXISTS idx_pma_trade       ON pma_approval(trade_name);
"""

REQUIRED = ("pma_number", "source_url")
COLUMNS = ("pma_number", "supplement_number", "applicant", "trade_name", "generic_name",
           "product_code", "decision_date", "date_received", "decision_code", "supplement_type",
           "supplement_reason", "advisory_committee", "city", "state", "device_class",
           "regulation_number", "source_url", "source_field", "fetched_at")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_rows(path: Path) -> tuple[list[dict], list[dict]]:
    usable, rejected = [], []
    with path.open(encoding="utf-8") as handle:
        for number, line in enumerate(handle, 1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except ValueError as problem:
                rejected.append({"line": number, "reason": "invalid JSON: %s" % problem})
                continue
            missing = [key for key in REQUIRED if not str(row.get(key) or "").strip()]
            if missing:
                rejected.append({"line": number, "reason": "missing %s" % ", ".join(missing)})
                continue
            item = {key: row.get(key) for key in COLUMNS}
            item["pma_number"] = str(item["pma_number"]).strip()
            # A missing supplement is the original approval, not a null: making it '' keeps the
            # primary key total and lets a lookup for "the approval itself" be a plain equality.
            item["supplement_number"] = str(item.get("supplement_number") or "").strip()
            usable.append(item)
    return usable, rejected


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, help="reference store to write into")
    parser.add_argument("--source", required=True, help="pma JSONL")
    parser.add_argument("--dry-run", action="store_true", help="validate without writing")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    source = Path(args.source)
    if not source.is_file():
        print("no such file: %s" % source, file=sys.stderr)
        return 2
    usable, rejected = read_rows(source)
    if not usable:
        print("no usable rows in %s" % source, file=sys.stderr)
        return 2

    before = new = 0
    people = trials = 0
    if args.dry_run:
        applicants = len({row["applicant"] for row in usable if row["applicant"]})
        approvals = len({row["pma_number"] for row in usable})
    else:
        connection = sqlite3.connect(args.db, timeout=120)
        try:
            connection.executescript(SCHEMA)
            before = connection.execute("SELECT COUNT(*) FROM pma_approval").fetchone()[0]
            placeholders = ", ".join(":%s" % key for key in COLUMNS)
            names = ", ".join(COLUMNS)
            stamp = now()
            with connection:      # one transaction: half an import is worse than none
                connection.executemany(
                    "INSERT OR REPLACE INTO pma_approval (%s, imported_at) VALUES (%s, :imported_at)"
                    % (names, placeholders),
                    [{**row, "imported_at": stamp} for row in usable])
            after = connection.execute("SELECT COUNT(*) FROM pma_approval").fetchone()[0]
            new = after - before
            applicants = connection.execute(
                "SELECT COUNT(DISTINCT applicant) FROM pma_approval").fetchone()[0]
            approvals = connection.execute(
                "SELECT COUNT(DISTINCT pma_number) FROM pma_approval").fetchone()[0]
        finally:
            connection.close()

    report = {
        "source": str(source), "rows_read": len(usable), "rejected": len(rejected),
        "table_rows_before": before, "table_rows_after": before + new, "new_rows": new,
        "applicants": applicants, "pma_numbers": approvals, "dry_run": bool(args.dry_run),
        "rejected_examples": rejected[:5],
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("read %d usable rows, rejected %d" % (len(usable), len(rejected)))
        for example in rejected[:5]:
            print("  rejected line %(line)s: %(reason)s" % example)
        if args.dry_run:
            print("dry run: table untouched; %d PMA numbers from %d applicants"
                  % (approvals, applicants))
        else:
            print("table rows %d -> %d (+%d), %d PMA numbers from %d applicants"
                  % (before, before + new, new, approvals, applicants))
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
