#!/usr/bin/env python3
"""Read-only coverage audit of regulatory events against a saved official matrix.

The Phase III 90-day matrix records official openFDA 510(k)/PMA/recall IDs. This tool
asks the *current* radar database which of those official IDs have at least one
intel_event, which are missing, and how many extra event rows share one official ID.
It never writes the database and never guesses an identity when extra_json is absent.

Usage:
    python tools/ops/regulatory_gap_audit.py --db radar.db --matrix matrix.json
    python tools/ops/regulatory_gap_audit.py --db radar.db --matrix matrix.json --json
    python tools/ops/regulatory_gap_audit.py --db radar.db --matrix matrix.json --out report.json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SOURCE_IDS = ("openfda_recall", "openfda_510k", "openfda_pma")


def _official_key(source: str, extra: Any) -> str | None:
    if not isinstance(extra, dict):
        return None
    if source == "openfda_recall":
        value = str(extra.get("recall_number") or "").strip()
    elif source == "openfda_510k":
        value = str(extra.get("k_number") or "").strip()
    elif source == "openfda_pma":
        pma = str(extra.get("pma_number") or "").strip()
        supp = str(extra.get("supplement_number") or "").strip()
        value = pma + ("/" + supp if pma and supp else "")
    else:
        return None
    return value.upper() or None


def audit(db: Path, matrix: dict[str, Any]) -> dict[str, Any]:
    """Compare current intel_event rows with matrix official IDs. Strictly read-only."""
    path = db.resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    cases = matrix.get("cases")
    if not isinstance(cases, list) or not cases:
        raise ValueError("matrix JSON must contain a non-empty cases list")
    official: dict[str, set[str]] = {s: set() for s in SOURCE_IDS}
    recorded_found: dict[str, set[str]] = {s: set() for s in SOURCE_IDS}
    recorded_any: dict[str, set[str]] = {s: set() for s in SOURCE_IDS}
    for case in cases:
        source = str(case.get("source") or "")
        oid = str(case.get("official_id") or "").strip().upper()
        if source not in official or not oid:
            continue
        if oid in official[source]:
            raise ValueError(f"duplicate official id in matrix: {source} {oid}")
        official[source].add(oid)
        if "medradar_found" in case and case["medradar_found"] is not None:
            recorded_any[source].add(oid)
            if case["medradar_found"]:
                recorded_found[source].add(oid)

    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows_by_source: dict[str, Counter[str]] = {s: Counter() for s in SOURCE_IDS}
    invalid: Counter[str] = Counter()
    unidentified: Counter[str] = Counter()
    try:
        sql = "SELECT source_id, extra_json FROM intel_event WHERE source_id IN (?,?,?)"
        for row in con.execute(sql, SOURCE_IDS):
            source = row["source_id"]
            try:
                extra = json.loads(row["extra_json"] or "{}")
            except (TypeError, ValueError):
                invalid[source] += 1
                continue
            key = _official_key(source, extra)
            if key:
                rows_by_source[source][key] += 1
            else:
                unidentified[source] += 1
    finally:
        con.close()

    result_sources: dict[str, Any] = {}
    total_official = total_present = total_missing = total_rows = total_excess = 0
    for source in SOURCE_IDS:
        expected = official[source]
        counts = rows_by_source[source]
        present = expected & set(counts)
        missing = expected - present
        unexpected = set(counts) - expected
        rows_present = sum(counts[oid] for oid in present)
        duplicates = sorted(oid for oid in present if counts[oid] > 1)
        excess = rows_present - len(present)
        recorded = recorded_any[source]
        record_found = recorded_found[source]
        record_missing = recorded - record_found
        delta = {
            "newly_present_since_matrix": len(present & record_missing),
            "still_missing_since_matrix": len(missing & record_missing),
            "regressed_since_matrix": len(missing & record_found),
        } if recorded else None
        result_sources[source] = {
            "official_unique": len(expected),
            "present_unique": len(present),
            "missing_count": len(missing),
            "coverage_pct": round(100.0 * len(present) / len(expected), 2) if expected else None,
            "missing_ids": sorted(missing),
            "event_rows_for_official_ids": rows_present,
            "excess_event_rows": excess,
            "official_ids_with_multiple_rows": len(duplicates),
            "duplicate_official_ids": duplicates,
            "present_ids_not_in_matrix": sorted(unexpected),
            "unidentified_rows": unidentified[source],
            "invalid_json_rows": invalid[source],
            "recorded_matrix_found": len(record_found) if recorded else None,
            "delta_vs_recorded_matrix": delta,
        }
        total_official += len(expected)
        total_present += len(present)
        total_missing += len(missing)
        total_rows += rows_present
        total_excess += excess
    return {
        "schema": "medradar.ops.regulatory_gap_audit.v1",
        "db": str(path), "db_mode": "ro",
        "matrix_schema": matrix.get("schema"), "matrix_generated_for_date": matrix.get("generated_for_date"),
        "official_window": matrix.get("official_window"),
        "sources": result_sources,
        "totals": {
            "official_unique": total_official, "present_unique": total_present,
            "missing_count": total_missing,
            "coverage_pct": round(100.0 * total_present / total_official, 2) if total_official else None,
            "event_rows_for_official_ids": total_rows, "excess_event_rows": total_excess,
            "missing_by_source": {s: result_sources[s]["missing_count"] for s in SOURCE_IDS},
        },
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="regulatory_gap_audit", description=__doc__)
    parser.add_argument("--db", required=True, help="radar.db path (opened read-only)")
    parser.add_argument("--matrix", required=True, help="saved Phase III official matrix JSON")
    parser.add_argument("--json", action="store_true", help="print full JSON")
    parser.add_argument("--out", help="also write full JSON to this path (radar.db remains read-only)")
    args = parser.parse_args(argv)
    matrix = json.loads(Path(args.matrix).read_text(encoding="utf-8"))
    report = audit(Path(args.db), matrix)
    if args.out:
        Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        for source, item in report["sources"].items():
            print(f"{source:<16} present {item['present_unique']}/{item['official_unique']} · "
                  f"missing {item['missing_count']} · rows {item['event_rows_for_official_ids']} "
                  f"(+{item['excess_event_rows']} excess, {item['official_ids_with_multiple_rows']} duplicate ids)")
        print(f"TOTAL            present {report['totals']['present_unique']}/{report['totals']['official_unique']} · "
              f"missing {report['totals']['missing_count']} · excess rows {report['totals']['excess_event_rows']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
