"""Project PMA observations from the ledger into `pma_approval`, the table pages read.

Why this is a module and not only a tool
----------------------------------------
`tools/project_pma.py` works from a checkout, but the scheduler box has no stable path to a release
directory - the directories are named by commit hash, and the ops units either use `-m module`
(the web service, `medradar-radar-health`) or call a script under `/srv/medradar/ops` that does not
ship with the code. A projection that must run every cycle cannot live at a path that changes with
each deploy.

So the logic lives here, the CLI exposes it as `radar project-pma`, and `tools/project_pma.py`
becomes a thin wrapper for use from a checkout. One implementation, two entry points.

What it reads
-------------
`observation` holds identity (no business fields) and `observation_version` holds the payload, so
the join is on the latest version of each observation. Measured 2026-12-05: 999 `openfda_pma`
observations, each payload carrying pma_number, supplement_number, applicant, trade_name,
generic_name, product_code, decision_date, decision_code, supplement_type, supplement_reason,
advisory_committee_description, pma_type, expedited_review_flag and docket_number.

Why a projection and not another importer
-----------------------------------------
`tools/import_pma.py` loads a JSONL file once: that is the backfill, 57,478 rows, supplying the
history the collection loop will never re-observe. This module supplies the change. Same schema,
same key `(pma_number, supplement_number)`, so both are `INSERT OR REPLACE` and either can run
twice without harm. Measured: the ledger alone covers 1.7% of Medtronic's rows, so dropping the
backfill would understate the count a reader is most likely to check.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .adapters._text import clean_text  # noqa: F401  (kept for callers importing it from here)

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
CREATE INDEX IF NOT EXISTS idx_pma_applicant    ON pma_approval(applicant);
CREATE INDEX IF NOT EXISTS idx_pma_product_code ON pma_approval(product_code);
CREATE INDEX IF NOT EXISTS idx_pma_decision     ON pma_approval(decision_date);
CREATE INDEX IF NOT EXISTS idx_pma_trade        ON pma_approval(trade_name);
"""

#: Only the latest version of each observation is current; projecting older versions as well would
#: let history overwrite the present.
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


class ProjectionError(RuntimeError):
    """Raised when there is nothing to project, which is a state and not a crash."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _first(value):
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
        "device_class": _first(payload.get("device_class")),
        "regulation_number": _first(payload.get("regulation_number")),
        "source_url": source_url or "",
        "source_field": "openfda_pma observation %s" % official,
        "fetched_at": captured_at,
    }


def project(radar_dir: Path | str, db: Path | str, *, dry_run: bool = False) -> dict:
    """Copy the ledger's PMA observations into `pma_approval` and report what happened."""
    ledger_path = Path(radar_dir) / "radar.db"
    if not ledger_path.is_file():
        raise ProjectionError("no ledger at %s" % ledger_path)

    ledger = sqlite3.connect("file:%s?mode=ro" % ledger_path, uri=True)
    ledger.row_factory = sqlite3.Row
    try:
        readings = ledger.execute(OBSERVATIONS).fetchall()
    finally:
        ledger.close()
    if not readings:
        raise ProjectionError("no openfda_pma observations in the ledger; run the source first")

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

    before = new = 0
    if not dry_run:
        store = sqlite3.connect(str(db), timeout=120)
        try:
            store.executescript(SCHEMA)
            before = store.execute("SELECT COUNT(*) FROM pma_approval").fetchone()[0]
            names = ", ".join(COLUMNS)
            placeholders = ", ".join(":%s" % key for key in COLUMNS)
            stamp = _now()
            with store:
                store.executemany(
                    "INSERT OR REPLACE INTO pma_approval (%s, imported_at) VALUES (%s, :imported_at)"
                    % (names, placeholders),
                    [{**row, "imported_at": stamp} for row in rows])
            after = store.execute("SELECT COUNT(*) FROM pma_approval").fetchone()[0]
            new = after - before
        finally:
            store.close()

    return {
        "ledger_observations": len(readings), "projected_rows": len(rows),
        "rejected": len(rejected), "table_rows_before": before,
        "table_rows_after": before + new, "new_rows": new,
        "dry_run": bool(dry_run), "rejected_examples": rejected[:5],
    }


__all__ = ["COLUMNS", "ProjectionError", "SCHEMA", "project", "shape"]
