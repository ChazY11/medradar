"""Detect deterministic legacy repair debt for sources that cadence may skip.

Cadence is for *new discovery*.  It must not postpone a repair whose inputs are
already stored and whose writer is deployed.  This module is deliberately
read-only and narrow: it reports only defects a full rescan can repair without
inventing a time or an identity.

Measured production state, 2026-12-30 06:49 CST:

* 413/413 ``uspto_patents`` rows have a patent grant date in
  ``source_published_at`` but a null evidence ``published_at``;
* 291 ``nih_reporter`` rows have no stored canonical id although
  ``extra_json.project_num`` deterministically derives one.

The 11 undated NIH events are not included: their source lacks a date, so a
rescan cannot honestly fill it and would otherwise force every scan forever.
"""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import sqlite3
from typing import Any

from .schema import canonical_event_id

#: cadence gate name (cadence.toml / scan_events.sh) -> intel_event.source_id
GATE_SOURCES = {
    "uspto_patents": "uspto_patents",
    "nih_grants": "nih_reporter",
}

PATENT_MISSING_GRANT_DATE = "evidence_published_at_missing_but_grant_date_known"
CANONICAL_BLANK_BUT_DERIVABLE = "canonical_stored_blank_but_derivable"


def _filled(value: Any) -> bool:
    return value is not None and bool(str(value).strip())


def inspect_repair_debt(store: str | Path, gate: str, *, timeout: float = 5.0) -> dict[str, Any]:
    """Return what a full-window rescan of ``gate`` can deterministically repair.

    Raises on an unreadable database/schema so the caller can fail open and run
    the scanner rather than silently trusting cadence.
    """
    result: dict[str, Any] = {
        "gate": gate,
        "source_id": GATE_SOURCES.get(gate),
        "rows_scanned": 0,
        "repairable_rows": 0,
        "rules": {},
        "unreadable_evidence_rows": 0,
        "unreadable_extra_rows": 0,
    }
    source_id = result["source_id"]
    if not source_id:
        return result

    path = Path(store).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=timeout)
    rules: Counter[str] = Counter()
    affected: set[str] = set()
    try:
        rows = connection.execute(
            "SELECT event_id, evidence_json, source_published_at, extra_json, canonical_event_id "
            "FROM intel_event WHERE source_id = ? ORDER BY event_id",
            (source_id,),
        )
        for event_id, evidence_raw, source_published_at, extra_raw, stored_canonical in rows:
            result["rows_scanned"] += 1
            try:
                extra = json.loads(extra_raw or "{}")
            except (TypeError, ValueError):
                extra = {}
                result["unreadable_extra_rows"] += 1
            if not isinstance(extra, dict):
                extra = {}
                result["unreadable_extra_rows"] += 1

            if gate == "uspto_patents" and _filled(source_published_at) and extra.get("date_basis") == "patent_date":
                try:
                    evidence = json.loads(evidence_raw or "[]")
                except (TypeError, ValueError):
                    evidence = None
                    result["unreadable_evidence_rows"] += 1
                if isinstance(evidence, list) and any(
                    isinstance(item, dict)
                    and item.get("source_type") == "patent_registry"
                    and not _filled(item.get("published_at"))
                    for item in evidence
                ):
                    rules[PATENT_MISSING_GRANT_DATE] += 1
                    affected.add(str(event_id))

            if not _filled(stored_canonical) and canonical_event_id(extra):
                rules[CANONICAL_BLANK_BUT_DERIVABLE] += 1
                affected.add(str(event_id))
    finally:
        connection.close()

    result["repairable_rows"] = len(affected)
    result["rules"] = dict(sorted(rules.items()))
    return result
