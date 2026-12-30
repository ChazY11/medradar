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

Measured production follow-up, 2026-12-30 08:49 CST: after the first forced
NIH rescan healed 185 legacy rows, 106 derivable canonical blanks remained.
Reading them again on 2026-12-30 09:10 CST after PR2319 deployed showed two
distinct reasons a rescan still cannot heal them:

* 105 blanks already have a same-source stored winner with the *same*
  canonical and the same observation id.  ``EventStore.upsert`` matches the
  winner first, so the legacy duplicate is never visited; these belong to the
  versioned dedupe/merge path, not to a discovery rescan;
* 1 blank's observation is not emitted by the current full
  ``research.collect`` at all (its project was superseded by another award
  version with a different canonical).  It belongs to explicit canonical
  backfill and must be retained as a distinct historical version.

Counting either class as rescan debt makes cadence force the NIH gate every
round forever.  A derivable blank is rescan-repairable only when it has no
same-source stored canonical owner AND (for NIH) its observation is in the
current full scan's emitted set.  The two non-rescan classes are disclosed as
``canonical_duplicate_of_stored_winner_rows`` and
``rescan_unreachable_derivable_rows`` respectively.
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


def _nih_reachable_observation_ids(path: Path) -> set[str]:
    """Observation ids the current full NIH scan actually emits.

    This uses the scanner's own collection/filter/dedup rules rather than a
    second approximation that could drift.  The scan is read-only.  A real
    observation read failure is raised so the cadence gate fails open and runs
    the scanner instead of silently declaring the debt unreachable.
    """
    from .research import SOURCE_ID, collect

    events, failures = collect(str(path))
    if SOURCE_ID in failures:
        raise RuntimeError(failures[SOURCE_ID])
    reachable: set[str] = set()
    for event in events:
        observation_id = str((event.extra or {}).get("observation_id") or "").strip()
        if observation_id:
            reachable.add(observation_id)
    return reachable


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
        "rescan_unreachable_derivable_rows": 0,
        "canonical_duplicate_of_stored_winner_rows": 0,
    }
    source_id = result["source_id"]
    if not source_id:
        return result

    path = Path(store).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    reachable_observations = _nih_reachable_observation_ids(path) if gate == "nih_grants" else set()
    connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=timeout)
    rules: Counter[str] = Counter()
    affected: set[str] = set()
    try:
        stored_canonical_owners = {
            str(row[0]).strip()
            for row in connection.execute(
                "SELECT canonical_event_id FROM intel_event "
                "WHERE source_id = ? AND canonical_event_id IS NOT NULL AND trim(canonical_event_id) <> ''",
                (source_id,),
            )
        }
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

            derived_canonical = canonical_event_id(extra)
            if not _filled(stored_canonical) and derived_canonical:
                # The incoming event matches an existing nonblank canonical
                # owner before any blank legacy duplicate.  A rescan verifies
                # that winner and leaves this row alone: merging is the
                # repair, not another scan.
                if derived_canonical in stored_canonical_owners:
                    result["canonical_duplicate_of_stored_winner_rows"] += 1
                    continue
                if gate == "nih_grants":
                    observation_id = str(extra.get("observation_id") or "").strip()
                    if observation_id not in reachable_observations:
                        result["rescan_unreachable_derivable_rows"] += 1
                        continue
                rules[CANONICAL_BLANK_BUT_DERIVABLE] += 1
                affected.add(str(event_id))
    finally:
        connection.close()

    result["repairable_rows"] = len(affected)
    result["rules"] = dict(sorted(rules.items()))
    return result
