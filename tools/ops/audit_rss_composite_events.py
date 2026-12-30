#!/usr/bin/env python3
"""Read-only review queue for RSS leads that may mix several unrelated articles.

This tool never edits the ledger.  It is deliberately narrower than a claim of
RSS accuracy: it reports rows where more than one distinct evidence quote was
merged AND a stored primary subject does not occur in the current title.
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

SCHEMA_ID = "medradar.audit.rss_composite_events.v0_1"
PRIMARY_ROLES = {"subject", "owner"}
RULE = "more than one distinct normalized evidence quote AND at least one stored primary subject is absent from the normalized current title"


def _norm(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def _json_list(raw: object) -> list[Any]:
    try:
        value = json.loads(raw or "[]")
    except (TypeError, ValueError):
        return []
    return value if isinstance(value, list) else []


def audit(db: str | Path) -> dict[str, Any]:
    path = Path(db).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True, timeout=15)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT event_id,source_id,event_type,title,entities_json,evidence_json,extra_json,"
            "first_detected_at,updated_at FROM intel_event "
            "WHERE source_id GLOB 'news_*' OR source_id GLOB 'ir_*' "
            "ORDER BY source_id,event_id"
        ).fetchall()
    finally:
        con.close()

    candidates: list[dict[str, Any]] = []
    by_source: Counter[str] = Counter()
    missing_subject = 0
    for row in rows:
        by_source[str(row["source_id"])] += 1
        entities = _json_list(row["entities_json"])
        subjects = [str(e.get("name") or "").strip() for e in entities
                    if isinstance(e, dict) and str(e.get("role") or "").lower() in PRIMARY_ROLES
                    and str(e.get("name") or "").strip()]
        evidence = [e for e in _json_list(row["evidence_json"]) if isinstance(e, dict)]
        urls = {str(e.get("url") or "") for e in evidence if e.get("url")}
        quotes = {_norm(e.get("quote")) for e in evidence if _norm(e.get("quote"))}
        title = _norm(row["title"])
        subject_in_title = all(_norm(name) in title for name in subjects) if subjects else False
        if subjects and not subject_in_title:
            missing_subject += 1
        if not subjects or len(quotes) <= 1 or subject_in_title:
            continue
        try:
            extra = json.loads(row["extra_json"] or "{}")
        except (TypeError, ValueError):
            extra = {}
        candidates.append({
            "event_id": row["event_id"], "source_id": row["source_id"],
            "event_type": row["event_type"], "title": row["title"],
            "subjects": subjects, "stored_feed": extra.get("feed") if isinstance(extra, dict) else None,
            "evidence_count": len(evidence), "unique_urls": len(urls),
            "unique_quotes": len(quotes), "first_detected_at": row["first_detected_at"],
            "updated_at": row["updated_at"],
        })
    return {
        "schema": SCHEMA_ID, "mode": "read-only", "db": str(path), "db_written": False,
        "scanned_events": len(rows), "by_source": dict(sorted(by_source.items())),
        "rule": RULE, "advisory_subject_missing_from_title": missing_subject,
        "review_candidate_count": len(candidates),
        "review_candidates": candidates,
        "boundary": "Triage candidates only; not a total count of RSS errors and not an accuracy metric. No row is modified, quarantined or deleted.",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="audit_rss_composite_events", description=__doc__)
    parser.add_argument("--db", required=True)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    result = audit(args.db)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"read-only scanned={result['scanned_events']} candidates={result['review_candidate_count']}")
        for c in result["review_candidates"]:
            print(f"  {c['event_id']} {c['source_id']} quotes={c['unique_quotes']} subjects={c['subjects']} title={c['title'][:100]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
