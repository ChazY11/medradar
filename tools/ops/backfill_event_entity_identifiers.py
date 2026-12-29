#!/usr/bin/env python3
"""Backfill curated canonical identifiers onto existing intel_event company entities.

This is deliberately narrow: only entities whose role is a company-like role, whose
identifier is empty, and whose stored raw or normalized name exactly matches the
hand-curated ``entity_alias.ALIASES`` table gain an identifier. Raw is checked first;
the stored normalized name is checked when raw is empty or does not match. Names,
roles, event ids, titles,
timestamps and every other column remain unchanged. Unknown names stay verbatim.

Default is read-only dry-run. Apply requires a new backup path; the SQLite backup is
completed before the single UPDATE transaction starts. Only entities_json is changed.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from medradar.intelligence.events.entity_alias import canonical, is_known  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
COMPANY_ROLES = frozenset({
    "manufacturer", "subject", "owner", "supplier", "acquirer", "target", "partner",
    "company", "issuer", "seller",
})
ENRICHABLE_RESOLUTION = frozenset({None, "", "verbatim", "alias"})


def enrich_entities(entities: Any) -> tuple[Any, list[tuple[str, str]]]:
    """Return enriched copy plus [(role, identifier)] for entities actually changed."""
    if not isinstance(entities, list):
        return entities, []
    changed: list[tuple[str, str]] = []
    out = []
    for entity in entities:
        if not isinstance(entity, dict):
            out.append(entity)
            continue
        item = dict(entity)
        role = str(item.get("role") or "").strip().lower()
        existing_id = item.get("identifier")
        resolution = item.get("resolved_by")
        if role in COMPANY_ROLES and not existing_id and resolution in ENRICHABLE_RESOLUTION:
            raw = str(item.get("raw") or "").strip()
            name = str(item.get("name") or "").strip()
            # Exact curated lookup only: prefer the source raw literal, then the
            # already-normalized stored name (e.g. HK listings with board/stock suffixes).
            candidate = raw if raw and is_known(raw) else (name if name and is_known(name) else "")
            if candidate:
                key = canonical(candidate)
                item["identifier"] = key
                item["resolved_by"] = "alias"
                changed.append((role, key))
        out.append(item)
    return out, changed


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
    counts = {
        "mode": "apply" if apply else "dry-run",
        "db": str(path),
        "scanned_events": 0, "changed_events": 0, "changed_entities": 0,
        "already_identified_entities": 0, "invalid_json_events": 0, "nonlist_entities_events": 0,
        "identified_events_before": 0, "identified_events_after": 0,
        "identified_entities_before": 0, "identified_entities_after": 0,
        "by_role": {}, "by_identifier": {}, "sample_changes": [],
    }
    roles: Counter[str] = Counter()
    identifiers: Counter[str] = Counter()
    samples: list[dict[str, Any]] = []
    try:
        rows = con.execute("SELECT event_id, entities_json FROM intel_event ORDER BY event_id").fetchall()
        if apply:
            backup_path.parent.mkdir(parents=True, exist_ok=True)
            bconn = sqlite3.connect(backup_path)
            try:
                con.backup(bconn)
            finally:
                bconn.close()
            con.execute("BEGIN IMMEDIATE")
        try:
            for row in rows:
                counts["scanned_events"] += 1
                try:
                    entities = json.loads(row["entities_json"] or "[]")
                except (TypeError, ValueError):
                    counts["invalid_json_events"] += 1
                    continue
                if not isinstance(entities, list):
                    counts["nonlist_entities_events"] += 1
                    continue
                identified_before = sum(1 for e in entities if isinstance(e, dict) and e.get("identifier"))
                counts["already_identified_entities"] += identified_before
                counts["identified_entities_before"] += identified_before
                counts["identified_events_before"] += int(identified_before > 0)
                enriched, changed = enrich_entities(entities)
                identified_after = sum(1 for e in enriched if isinstance(e, dict) and e.get("identifier"))
                counts["identified_entities_after"] += identified_after
                counts["identified_events_after"] += int(identified_after > 0)
                if not changed:
                    continue
                counts["changed_events"] += 1
                counts["changed_entities"] += len(changed)
                for role, key in changed:
                    roles[role] += 1
                    identifiers[key] += 1
                if len(samples) < 8:
                    samples.append({
                        "event_id": row["event_id"],
                        "gained": [{"role": role, "identifier": key} for role, key in changed],
                    })
                if apply:
                    con.execute("UPDATE intel_event SET entities_json=? WHERE event_id=?",
                                (json.dumps(enriched, ensure_ascii=False), row["event_id"]))
            if apply:
                con.commit()
        except Exception:
            if apply:
                con.rollback()
            raise
    finally:
        con.close()
    counts["by_role"] = dict(roles.most_common())
    counts["by_identifier"] = dict(identifiers.most_common())
    counts["sample_changes"] = samples
    return counts


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="backfill_event_entity_identifiers", description=__doc__)
    ap.add_argument("--db", required=True, help="radar.db path")
    ap.add_argument("--apply", action="store_true", help="write changes; requires --backup NEW_PATH")
    ap.add_argument("--backup", help="new SQLite backup file created before any update")
    ap.add_argument("--json", action="store_true", help="print full JSON report")
    args = ap.parse_args(argv)
    if args.apply and not args.backup:
        ap.error("--apply requires --backup NEW_PATH")
    result = run(args.db, apply=args.apply, backup=args.backup)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"  {result['mode']}: scanned {result['scanned_events']} events · changed {result['changed_events']} "
              f"events / {result['changed_entities']} entities · already identified {result['already_identified_entities']} · "
              f"invalid JSON {result['invalid_json_events']} · non-list {result['nonlist_entities_events']}")
        print(f"  events with any identifier: {result['identified_events_before']} -> "
              f"{result['identified_events_after']} · entities: {result['identified_entities_before']} -> "
              f"{result['identified_entities_after']}")
        print("  canonical ids: " + json.dumps(result["by_identifier"], ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
