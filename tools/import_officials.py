#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Load the collected trial officials into a table the rest of the code can query.

Why a table and not a JSONL
---------------------------
`officials.jsonl` on the collector box is a file nobody can join against. The claim it carries is
narrow and exact - "this person is recorded as an official of this trial, whose lead sponsor is
this company" - so it belongs beside `trial`, in the store every page already reads.

What this table is not
----------------------
It is not a deduplicated expert registry. `person` holds the string ClinicalTrials.gov published,
including the entries that are companies rather than people and the ones spelled three ways.
Collapsing those is a decision with a paper trail (CONSTITUTION 3), so it is not made here:
`tools/person_audit.py` measures the ambiguity and the decision stays separate.

Idempotency
-----------
The key is (nct_id, person, role). Re-importing the same file changes nothing, and a person whose
affiliation changed upstream updates in place. Measured on the first 1,871 rows: 0 duplicate keys,
0 rows missing `source_url`, so the key holds for the real payload and not only in theory.

    python3 tools/import_officials.py --db reference.db --source officials.jsonl
    python3 tools/import_officials.py --db reference.db --source officials.jsonl --dry-run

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
CREATE TABLE IF NOT EXISTS trial_official (
    nct_id       TEXT NOT NULL,
    person       TEXT NOT NULL,
    role         TEXT NOT NULL,
    affiliation  TEXT,
    lead_sponsor TEXT,
    source_url   TEXT NOT NULL,
    source_field TEXT,
    fetched_at   TEXT,
    imported_at  TEXT NOT NULL,
    PRIMARY KEY (nct_id, person, role)
);
CREATE INDEX IF NOT EXISTS idx_trial_official_person  ON trial_official(person);
CREATE INDEX IF NOT EXISTS idx_trial_official_sponsor ON trial_official(lead_sponsor);
CREATE INDEX IF NOT EXISTS idx_trial_official_trial   ON trial_official(nct_id);
"""

REQUIRED = ("nct_id", "person", "role", "source_url")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_rows(path: Path) -> tuple[list[dict], list[dict]]:
    """Return (usable, rejected). A row without a locator is rejected, never guessed at."""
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
                # Never fabricate a locator: a row that cannot be pointed back at its record is
                # not evidence, and CONSTITUTION 1 outranks the convenience of keeping it.
                rejected.append({"line": number,
                                 "reason": "missing %s" % ", ".join(missing),
                                 "nct_id": row.get("nct_id")})
                continue
            usable.append({
                "nct_id": str(row["nct_id"]).strip(),
                "person": str(row["person"]).strip(),
                "role": str(row["role"]).strip(),
                "affiliation": (row.get("affiliation") or None),
                "lead_sponsor": (row.get("lead_sponsor") or None),
                "source_url": str(row["source_url"]).strip(),
                "source_field": (row.get("source_field") or None),
                "fetched_at": (row.get("fetched_at") or None),
            })
    return usable, rejected


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", required=True, help="reference store to write into")
    parser.add_argument("--source", required=True, help="officials JSONL")
    parser.add_argument("--dry-run", action="store_true",
                        help="read and validate without writing")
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

    before = 0
    inserted = 0
    if not args.dry_run:
        connection = sqlite3.connect(args.db, timeout=60)
        try:
            connection.executescript(SCHEMA)
            before = connection.execute("SELECT COUNT(*) FROM trial_official").fetchone()[0]
            stamp = now()
            with connection:  # one transaction: a half-imported table is worse than no import
                connection.executemany(
                    "INSERT OR REPLACE INTO trial_official"
                    " (nct_id, person, role, affiliation, lead_sponsor, source_url,"
                    "  source_field, fetched_at, imported_at)"
                    " VALUES (:nct_id, :person, :role, :affiliation, :lead_sponsor,"
                    " :source_url, :source_field, :fetched_at, :imported_at)",
                    [{**row, "imported_at": stamp} for row in usable])
            after = connection.execute("SELECT COUNT(*) FROM trial_official").fetchone()[0]
            inserted = after - before
            people = connection.execute(
                "SELECT COUNT(DISTINCT person) FROM trial_official").fetchone()[0]
            trials = connection.execute(
                "SELECT COUNT(DISTINCT nct_id) FROM trial_official").fetchone()[0]
        finally:
            connection.close()
    else:
        people = len({row["person"] for row in usable})
        trials = len({row["nct_id"] for row in usable})

    report = {
        "source": str(source), "rows_read": len(usable), "rejected": len(rejected),
        "table_rows_before": before, "table_rows_after": before + inserted,
        "new_rows": inserted, "people": people, "trials": trials,
        "dry_run": bool(args.dry_run),
        "rejected_examples": rejected[:5],
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("read %d usable rows, rejected %d" % (len(usable), len(rejected)))
        for example in rejected[:5]:
            print("  rejected line %(line)s: %(reason)s" % example)
        if args.dry_run:
            print("dry run: table untouched; would cover %d people across %d trials"
                  % (people, trials))
        else:
            print("table rows %d -> %d (+%d), %d people across %d trials"
                  % (before, before + inserted, inserted, people, trials))
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
