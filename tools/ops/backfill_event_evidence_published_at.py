#!/usr/bin/env python3
"""Versioned backfill for three deterministic legacy evidence-publication defects.

Rules are source-specific and never invent a missing time:

1. openfda_maude: evidence.published_at compact YYYYMMDD -> the same date in ISO
   YYYY-MM-DD (the event already carries that normalized date_received).
2. usaspending_procurement: evidence.published_at snapshot value -> event
   source_published_at (the FPDS last_modified lower bound already audited on the
   event). Only rows with latency_basis=lower_bound_from_fpds_last_modified qualify.
3. uspto_patents: missing evidence.published_at -> event source_published_at
   (grant date), only when extra.date_basis=patent_date. Existing non-empty values
   are not overwritten.

Unknown shapes, missing prerequisite fields and unrelated sources stay untouched.
Default mode opens SQLite read-only and reports projected post-state. Apply requires
a new backup path; the backup is completed before one transaction changes only
evidence_json, content_signature (cleared for re-signing) and updated_at. Before
any write, the completed backup must pass PRAGMA quick_check=ok. After commit a
read-only second pass proves idempotence; any remaining planned change is an error.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _sqlite_quick_check(path: str | Path) -> str:
    resolved = Path(path).resolve()
    con = sqlite3.connect(f"file:{resolved.as_posix()}?mode=ro", uri=True)
    try:
        rows = [str(row[0]) for row in con.execute("PRAGMA quick_check")]
        return "; ".join(rows) if rows else "no-result"
    finally:
        con.close()


def _filled(value: Any) -> bool:
    return value is not None and bool(str(value).strip())


def _canonical_iso(value: Any) -> bool:
    if not _filled(value):
        return False
    text = str(value).strip()
    if len(text) < 10 or text[4] != "-" or text[7] != "-":
        return False
    try:
        datetime.fromisoformat(text[:-1] + "+00:00" if text.endswith("Z") else text)
    except ValueError:
        return False
    return True


def _compact_to_iso(value: Any) -> str | None:
    if not isinstance(value, str) or len(value) != 8 or not value.isdigit():
        return None
    try:
        return datetime.strptime(value, "%Y%m%d").date().isoformat()
    except ValueError:
        return None


def _shape(items: list[Any]) -> tuple[int, int]:
    """Return (missing published_at item count, non-ISO published_at item count)."""
    missing = non_iso = 0
    for item in items:
        if not isinstance(item, dict):
            continue
        value = item.get("published_at")
        if not _filled(value):
            missing += 1
        elif not _canonical_iso(value):
            non_iso += 1
    return missing, non_iso


def run(db: str | Path, *, apply: bool = False, backup: str | Path | None = None) -> dict[str, Any]:
    path = Path(db).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    if apply and not backup:
        raise ValueError("apply requires a new backup path")
    backup_path = Path(backup).resolve() if backup else None
    if apply and backup_path.exists():
        raise FileExistsError(f"backup path already exists: {backup_path}")

    mode = "" if apply else "?mode=ro"
    con = sqlite3.connect(f"file:{path.as_posix()}{mode}", uri=True)
    con.row_factory = sqlite3.Row
    rules: Counter[str] = Counter()
    counters: Counter[str] = Counter()
    samples: list[dict[str, Any]] = []
    stamp = _now()
    result: dict[str, Any] = {
        "mode": "apply" if apply else "dry-run", "db": str(path),
        "scanned_events": 0, "changed_events": 0, "changed_items": 0,
        "invalid_json_events": 0, "nonlist_evidence_events": 0, "non_dict_items": 0,
        "by_rule": {}, "sample_changes": [],
        "missing_published_at_items_before": 0, "missing_published_at_items_after_projected": 0,
        "events_missing_published_at_before": 0, "events_missing_published_at_after_projected": 0,
        "non_iso_published_at_items_before": 0, "non_iso_published_at_items_after_projected": 0,
        "events_with_non_iso_published_at_before": 0, "events_with_non_iso_published_at_after_projected": 0,
        "dated_complete_events_before": 0, "dated_complete_events_after_projected": 0,
        "procurement_exact_mismatch_events_before": 0, "procurement_exact_mismatch_events_after_projected": 0,
        "procurement_date_mismatch_events_before": 0, "procurement_date_mismatch_events_after_projected": 0,
        "backup_path": None, "backup_quick_check": None,
        "second_pass_changed_events": None, "second_pass_changed_items": None, "idempotent": None,
    }
    try:
        rows = con.execute(
            "SELECT event_id,source_id,evidence_json,source_published_at,extra_json,"
            "content_signature,updated_at FROM intel_event ORDER BY event_id"
        ).fetchall()
        if apply:
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            bconn = sqlite3.connect(backup_path)
            try:
                con.backup(bconn)
            finally:
                bconn.close()
            backup_check = _sqlite_quick_check(backup_path)
            if backup_check != "ok":
                raise RuntimeError(f"backup quick_check failed: {backup_check}")
            result["backup_path"] = str(backup_path)
            result["backup_quick_check"] = backup_check
            con.execute("BEGIN IMMEDIATE")
        try:
            for row in rows:
                result["scanned_events"] += 1
                try:
                    evidence = json.loads(row["evidence_json"] or "[]")
                except (TypeError, ValueError):
                    result["invalid_json_events"] += 1
                    continue
                if not isinstance(evidence, list):
                    result["nonlist_evidence_events"] += 1
                    continue
                if not evidence:
                    continue
                missing_before, noniso_before = _shape(evidence)
                result["missing_published_at_items_before"] += missing_before
                result["non_iso_published_at_items_before"] += noniso_before
                result["events_missing_published_at_before"] += int(missing_before > 0)
                result["events_with_non_iso_published_at_before"] += int(noniso_before > 0)
                result["dated_complete_events_before"] += int(missing_before == 0)

                source_id = str(row["source_id"] or "")
                event_source = str(row["source_published_at"] or "").strip() or None
                try:
                    extra = json.loads(row["extra_json"] or "{}")
                except (TypeError, ValueError):
                    extra = {}
                if not isinstance(extra, dict):
                    extra = {}
                updated = [dict(item) if isinstance(item, dict) else item for item in evidence]
                result["non_dict_items"] += sum(not isinstance(item, dict) for item in updated)
                changes: list[dict[str, Any]] = []

                for index, item in enumerate(updated):
                    if not isinstance(item, dict):
                        continue
                    source_type = str(item.get("source_type") or "")
                    old = item.get("published_at")
                    if source_id == "openfda_maude" and source_type == "openfda_maude":
                        if _filled(old) and _canonical_iso(old):
                            counters["already_iso_maude_items"] += 1
                        else:
                            normalized = _compact_to_iso(old)
                            if normalized is None:
                                counters["skipped_unrecognized_maude_items"] += 1
                            elif normalized != old:
                                item["published_at"] = normalized
                                changes.append({"rule": "maude_compact_to_iso", "index": index,
                                                "old": old, "new": normalized})

                    elif source_id == "usaspending_procurement" and source_type == "usaspending":
                        if not event_source:
                            counters["skipped_procurement_missing_source_items"] += 1
                        elif extra.get("latency_basis") != "lower_bound_from_fpds_last_modified":
                            counters["skipped_procurement_basis_mismatch_items"] += 1
                        elif old == event_source:
                            counters["already_aligned_procurement_items"] += 1
                        else:
                            item["published_at"] = event_source
                            changes.append({"rule": "procurement_snapshot_to_fpds", "index": index,
                                            "old": old, "new": event_source})

                    elif source_id == "uspto_patents" and source_type == "patent_registry":
                        if _filled(old):
                            counters["already_dated_patent_items"] += 1
                        elif extra.get("date_basis") == "patent_date" and event_source:
                            item["published_at"] = event_source
                            changes.append({"rule": "patent_missing_grant_date", "index": index,
                                            "old": old, "new": event_source})
                        else:
                            counters["skipped_patent_missing_or_unconfirmed_grant_items"] += 1

                missing_after, noniso_after = _shape(updated)
                result["missing_published_at_items_after_projected"] += missing_after
                result["non_iso_published_at_items_after_projected"] += noniso_after
                result["events_missing_published_at_after_projected"] += int(missing_after > 0)
                result["events_with_non_iso_published_at_after_projected"] += int(noniso_after > 0)
                result["dated_complete_events_after_projected"] += int(missing_after == 0)

                if source_id == "usaspending_procurement":
                    before_vals = [item.get("published_at") for item in evidence
                                   if isinstance(item, dict) and item.get("source_type") == "usaspending"]
                    after_vals = [item.get("published_at") for item in updated
                                  if isinstance(item, dict) and item.get("source_type") == "usaspending"]
                    if event_source and before_vals:
                        if any(value != event_source for value in before_vals):
                            result["procurement_exact_mismatch_events_before"] += 1
                        if any(not _filled(value) or str(value)[:10] != event_source[:10] for value in before_vals):
                            result["procurement_date_mismatch_events_before"] += 1
                        if any(value != event_source for value in after_vals):
                            result["procurement_exact_mismatch_events_after_projected"] += 1
                        if any(not _filled(value) or str(value)[:10] != event_source[:10] for value in after_vals):
                            result["procurement_date_mismatch_events_after_projected"] += 1

                if not changes:
                    continue
                result["changed_events"] += 1
                result["changed_items"] += len(changes)
                for change in changes:
                    rules[change["rule"]] += 1
                if len(samples) < 10:
                    samples.append({"event_id": row["event_id"], "source_id": source_id,
                                    "changes": changes[:4], "change_count": len(changes)})
                if apply:
                    con.execute(
                        "UPDATE intel_event SET evidence_json=?, content_signature=NULL, updated_at=? "
                        "WHERE event_id=?",
                        (json.dumps(updated, ensure_ascii=False), stamp, row["event_id"]),
                    )
            if apply:
                con.commit()
        except Exception:
            if apply:
                con.rollback()
            raise
    finally:
        con.close()

    if apply:
        second = run(path, apply=False)
        result["second_pass_changed_events"] = second["changed_events"]
        result["second_pass_changed_items"] = second["changed_items"]
        result["idempotent"] = second["changed_events"] == 0 and second["changed_items"] == 0
        if not result["idempotent"]:
            raise RuntimeError(
                "post-apply idempotence check failed: "
                f"{second['changed_events']} events / {second['changed_items']} items still change"
            )

    result["by_rule"] = dict(rules)
    result["sample_changes"] = samples
    result.update(dict(counters))
    result["content_signatures_cleared_for_resign"] = result["changed_events"] if apply else 0
    result["apply_timestamp_utc"] = stamp if apply else None
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="backfill_event_evidence_published_at", description=__doc__)
    ap.add_argument("--db", required=True, help="radar.db path")
    ap.add_argument("--apply", action="store_true", help="write changes; requires --backup NEW_PATH")
    ap.add_argument("--backup", help="new SQLite backup file created before any update")
    ap.add_argument("--json", action="store_true", help="print full JSON report")
    args = ap.parse_args(argv)
    if args.apply and not args.backup:
        ap.error("--apply requires --backup NEW_PATH")
    if args.backup and not args.apply:
        ap.error("--backup requires --apply")
    result = run(args.db, apply=args.apply, backup=args.backup)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"  {result['mode']}: scanned {result['scanned_events']} events · changed {result['changed_events']} "
              f"events / {result['changed_items']} evidence items")
        print("  by rule: " + json.dumps(result["by_rule"], ensure_ascii=False))
        print(f"  missing published_at: {result['events_missing_published_at_before']} -> "
              f"{result['events_missing_published_at_after_projected']} events · "
              f"{result['missing_published_at_items_before']} -> {result['missing_published_at_items_after_projected']} items")
        print(f"  non-ISO published_at: {result['events_with_non_iso_published_at_before']} -> "
              f"{result['events_with_non_iso_published_at_after_projected']} events · "
              f"{result['non_iso_published_at_items_before']} -> {result['non_iso_published_at_items_after_projected']} items")
        print(f"  procurement mismatches (exact/date): "
              f"{result['procurement_exact_mismatch_events_before']}/{result['procurement_date_mismatch_events_before']} -> "
              f"{result['procurement_exact_mismatch_events_after_projected']}/{result['procurement_date_mismatch_events_after_projected']}")
        if result["mode"] == "apply":
            print(f"  backup quick_check: {result['backup_quick_check']} · "
                  f"second pass changed {result['second_pass_changed_events']} events / "
                  f"{result['second_pass_changed_items']} items · idempotent={result['idempotent']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
