#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Project PMA observations from the ledger into `pma_approval`, the table pages read.

Why a projection and not another importer
-----------------------------------------
`tools/import_pma.py` loads a JSONL file. That made `pma_approval` a third place where PMA facts
live, connected to neither the ledger nor the graph, and it would drift the first time the
collection loop wrote a row the file did not have.

The project already has the right shape for this: `radar.db` is the observation history and
`graph.db` is a materialised projection of it, rebuilt by a command. `pma_approval` is the same kind
of thing at a smaller scale - a query-optimised view of one source - so it is generated, not loaded.

What it reads
-------------
`observation` holds identity (30 columns, no business fields) and `observation_version` holds the
payload, so the join is on the latest version of each observation. Measured 2026-12-05 before this
tool existed: 999 `openfda_pma` observations, each with a payload carrying pma_number,
supplement_number, applicant, trade_name, generic_name, product_code, decision_date, decision_code,
supplement_type, supplement_reason, advisory_committee_description, pma_type, expedited_review_flag
and docket_number.

Idempotent by construction: the key is (pma_number, supplement_number), so re-projecting rewrites
the same rows rather than accumulating.

    python3 tools/project_pma.py --radar-dir /srv/medradar/data/radar --db reference_slim.db
    python3 tools/project_pma.py --radar-dir ... --db ... --dry-run

Exit codes: 0 projected, 1 rows rejected, 2 usage or input error.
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

#: Only the latest version of each observation is current; older versions are history and would
#: silently overwrite a newer row if they were projected too.
OBSERVATIONS = """
SELECT o.official_identifier, o.source_url, v.payload, v.captured_at
  FROM observation o
  JOIN observation_version v
    ON v.observation_id = o.observation_id
   AND v.version_id = o.latest_version_id
 WHERE o.source = 'openfda_pma'
"""

COLUMNS = ("pma_number", "supplement_number", "applicant", "trade_name", "generic_name",
           "product_code", "decision_date", "date_received", "decision_code", "supplement_type",
           "supplement_reason", "advisory_committee", "city", "state", "device_class",
           "regulation_number", "source_url", "source_field", "fetched_at")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


#: Same repair the collector applies, imported rather than copied: the first version of this tool
#: had no cleaning at all, so projecting the ledger put **123** trade names carrying C1 control
#: characters back into a table the JSONL path had already cleaned. Three copies of a rule is where
#: it stops being one.
from medradar.radar.adapters._text import clean_text  # noqa: E402  (after the stdlib imports)


def first_of(value):
    if isinstance(value, list):
        return str(value[0]) if value and value[0] is not None else None
    return value


def shape(payload: dict, official: str, source_url: str, captured_at: str) -> dict | None:
    """One ledger payload, flattened onto the projection's columns. Missing stays missing."""
    pma_number = clean_text(payload.get("pma_number")) or ""
    if not pma_number:
        return None
    return {
        "pma_number": pma_number,
        "supplement_number": clean_text(payload.get("supplement_number")) or "",
        "applicant": clean_text(payload.get("applicant")),
        "trade_name": clean_text(payload.get("trade_name")),
        "generic_name": clean_text(payload.get("generic_name")),
        "product_code": clean_text(payload.get("product_code")),
        "decision_date": clean_text(payload.get("decision_date")),
        "date_received": clean_text(payload.get("date_received")),
        "decision_code": clean_text(payload.get("decision_code")),
        "supplement_type": clean_text(payload.get("supplement_type")),
        "supplement_reason": clean_text(payload.get("supplement_reason")),
        # The projection's column is `advisory_committee`; openFDA's field carries the longer name.
        "advisory_committee": clean_text(payload.get("advisory_committee_description")),
        "city": clean_text(payload.get("city")),
        "state": clean_text(payload.get("state")),
        "device_class": first_of(payload.get("device_class")),
        "regulation_number": first_of(payload.get("regulation_number")),
        "source_url": source_url or "",
        "source_field": "openfda_pma observation %s" % official,
        "fetched_at": captured_at,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--radar-dir", required=True, help="directory holding radar.db")
    parser.add_argument("--db", required=True, help="reference store holding pma_approval")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    ledger_path = Path(args.radar_dir) / "radar.db"
    if not ledger_path.is_file():
        print("no ledger at %s" % ledger_path, file=sys.stderr)
        return 2

    ledger = sqlite3.connect("file:%s?mode=ro" % ledger_path, uri=True)
    ledger.row_factory = sqlite3.Row
    try:
        readings = ledger.execute(OBSERVATIONS).fetchall()
    finally:
        ledger.close()
    if not readings:
        print("no openfda_pma observations in the ledger; run the source first", file=sys.stderr)
        return 2

    rows, rejected = [], []
    for reading in readings:
        try:
            payload = json.loads(reading["payload"])
        except (ValueError, TypeError) as problem:
            rejected.append({"official": reading["official_identifier"], "reason": str(problem)})
            continue
        item = shape(payload, reading["official_identifier"], reading["source_url"],
                     reading["captured_at"])
        if item is None:
            rejected.append({"official": reading["official_identifier"], "reason": "no pma_number"})
            continue
        rows.append(item)

    before = projected = 0
    if not args.dry_run:
        store = sqlite3.connect(args.db, timeout=120)
        try:
            store.executescript(SCHEMA)
            before = store.execute("SELECT COUNT(*) FROM pma_approval").fetchone()[0]
            names = ", ".join(COLUMNS)
            placeholders = ", ".join(":%s" % key for key in COLUMNS)
            stamp = now()
            with store:
                store.executemany(
                    "INSERT OR REPLACE INTO pma_approval (%s, imported_at) VALUES (%s, :imported_at)"
                    % (names, placeholders),
                    [{**row, "imported_at": stamp} for row in rows])
            after = store.execute("SELECT COUNT(*) FROM pma_approval").fetchone()[0]
            projected = after - before
        finally:
            store.close()

    report = {
        "ledger_observations": len(readings), "projected_rows": len(rows),
        "rejected": len(rejected), "table_rows_before": before,
        "table_rows_after": before + projected, "new_rows": projected,
        "dry_run": bool(args.dry_run), "rejected_examples": rejected[:5],
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("ledger: %d observations -> %d rows, %d rejected"
              % (len(readings), len(rows), len(rejected)))
        for example in rejected[:5]:
            print("  rejected %(official)s: %(reason)s" % example)
        if args.dry_run:
            print("dry run: table untouched")
        else:
            print("pma_approval %d -> %d (+%d)" % (before, before + projected, projected))
    return 1 if rejected else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
