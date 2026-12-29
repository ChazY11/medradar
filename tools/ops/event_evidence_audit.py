#!/usr/bin/env python3
"""Read-only structural traceability audit of intel_event.evidence_json.

This checks whether every stored event points to at least one usable source record:
URL/source_type/quote/location/retrieved_at must be non-empty and URL must be http(s).
It separately reports whether every evidence item carries published_at: some upstream
records genuinely have no publish date, so temporal completeness is a distinct metric
and never fabricated from fetch time.

The database is opened with SQLite mode=ro. --out writes only the audit report.
Network reachability/content truth is out of scope; this is a structural completeness
instrument, not a claim that every cited source was re-fetched.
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
from urllib.parse import urlsplit

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CORE_FIELDS = ("url", "source_type", "quote", "location", "retrieved_at")
TEMPORAL_FIELD = "published_at"


def _filled(value: Any) -> bool:
    return value is not None and bool(str(value).strip())


def _canonical_iso_date(value: Any) -> bool:
    """True for an extended ISO date/datetime, not compact YYYYMMDD."""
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


def _valid_http_url(value: Any) -> bool:
    if not _filled(value):
        return False
    try:
        parts = urlsplit(str(value).strip())
    except ValueError:
        return False
    return parts.scheme in ("http", "https") and bool(parts.netloc)


def _empty_source() -> dict[str, Any]:
    return {
        "events": 0, "evidence_items": 0, "dict_items": 0, "non_dict_items": 0,
        "events_with_valid_nonempty_list": 0,
        "invalid_json_events": 0, "nonlist_events": 0, "empty_evidence_events": 0,
        "core_complete_events": 0, "core_incomplete_events": 0,
        "dated_complete_events": 0, "events_missing_published_at": 0,
        "events_with_invalid_url": 0, "events_with_non_dict_items": 0,
        "core_missing_items_by_field": {}, "core_missing_events_by_field": {},
        "published_at_missing_items": 0, "events_with_non_iso_published_at": 0,
        "non_iso_published_at_items": 0,
    }


def audit(db: str | Path, *, sample_limit: int = 10) -> dict[str, Any]:
    path = Path(db).resolve()
    if not path.is_file():
        raise FileNotFoundError(path)
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT event_id,source_id,event_type,evidence_json FROM intel_event ORDER BY event_id"
        ).fetchall()
    finally:
        con.close()

    totals = {
        "scanned_events": len(rows), "evidence_items": 0, "dict_items": 0, "non_dict_items": 0,
        "events_with_valid_nonempty_list": 0,
        "invalid_json_events": 0, "nonlist_events": 0, "empty_evidence_events": 0,
        "core_complete_events": 0, "core_incomplete_events": 0,
        "dated_complete_events": 0, "events_missing_published_at": 0,
        "events_with_invalid_url": 0, "events_with_non_dict_items": 0,
        "core_missing_items_by_field": Counter(), "core_missing_events_by_field": Counter(),
        "published_at_missing_items": 0, "events_with_non_iso_published_at": 0,
        "non_iso_published_at_items": 0,
    }
    sources: dict[str, dict[str, Any]] = {}
    samples: list[dict[str, Any]] = []

    def add_sample(event_id: str, source_id: str, reason: str, missing: list[str] | None = None) -> None:
        if len(samples) < max(0, sample_limit):
            item: dict[str, Any] = {"event_id": event_id, "source_id": source_id, "reason": reason}
            if missing is not None:
                item["missing_fields"] = missing
            samples.append(item)

    for row in rows:
        event_id = str(row["event_id"])
        source_id = str(row["source_id"] or "")
        src = sources.setdefault(source_id, _empty_source())
        src["events"] += 1
        try:
            value = json.loads(row["evidence_json"] or "[]")
        except (TypeError, ValueError):
            totals["invalid_json_events"] += 1
            src["invalid_json_events"] += 1
            totals["core_incomplete_events"] += 1
            src["core_incomplete_events"] += 1
            add_sample(event_id, source_id, "invalid_json")
            continue
        if not isinstance(value, list):
            totals["nonlist_events"] += 1
            src["nonlist_events"] += 1
            totals["core_incomplete_events"] += 1
            src["core_incomplete_events"] += 1
            add_sample(event_id, source_id, "nonlist_evidence")
            continue
        if not value:
            totals["empty_evidence_events"] += 1
            src["empty_evidence_events"] += 1
            totals["core_incomplete_events"] += 1
            src["core_incomplete_events"] += 1
            add_sample(event_id, source_id, "empty_evidence")
            continue

        totals["evidence_items"] += len(value)
        src["evidence_items"] += len(value)
        dicts = [item for item in value if isinstance(item, dict)]
        non_dict = len(value) - len(dicts)
        totals["dict_items"] += len(dicts)
        totals["non_dict_items"] += non_dict
        src["dict_items"] += len(dicts)
        src["non_dict_items"] += non_dict
        if non_dict:
            totals["events_with_non_dict_items"] += 1
            src["events_with_non_dict_items"] += 1

        event_missing_fields: set[str] = set()
        invalid_url_items = 0
        non_iso_published_at_items = 0
        for item in dicts:
            for field in (*CORE_FIELDS, TEMPORAL_FIELD):
                if not _filled(item.get(field)):
                    event_missing_fields.add(field)
                    if field == TEMPORAL_FIELD:
                        totals["published_at_missing_items"] += 1
                        src["published_at_missing_items"] += 1
                    else:
                        totals["core_missing_items_by_field"][field] += 1
                        src["core_missing_items_by_field"][field] = src["core_missing_items_by_field"].get(field, 0) + 1
                elif field == TEMPORAL_FIELD and not _canonical_iso_date(item.get(field)):
                    non_iso_published_at_items += 1
            if _filled(item.get("url")) and not _valid_http_url(item.get("url")):
                invalid_url_items += 1

        core_missing = sorted(event_missing_fields & set(CORE_FIELDS))
        temporal_missing = bool(event_missing_fields & {TEMPORAL_FIELD})
        if non_dict or invalid_url_items:
            core_ok = False
        else:
            core_ok = not core_missing
        if core_ok:
            totals["core_complete_events"] += 1
            src["core_complete_events"] += 1
        else:
            totals["core_incomplete_events"] += 1
            src["core_incomplete_events"] += 1
        if invalid_url_items:
            totals["events_with_invalid_url"] += 1
            src["events_with_invalid_url"] += 1
        if non_iso_published_at_items:
            totals["non_iso_published_at_items"] += non_iso_published_at_items
            totals["events_with_non_iso_published_at"] += 1
            src["non_iso_published_at_items"] += non_iso_published_at_items
            src["events_with_non_iso_published_at"] += 1
        if not temporal_missing:
            totals["dated_complete_events"] += 1
            src["dated_complete_events"] += 1
        else:
            totals["events_missing_published_at"] += 1
            src["events_missing_published_at"] += 1
        for field in core_missing:
            totals["core_missing_events_by_field"][field] += 1
            src["core_missing_events_by_field"][field] = src["core_missing_events_by_field"].get(field, 0) + 1
        totals["events_with_valid_nonempty_list"] += 1
        src["events_with_valid_nonempty_list"] += 1

        if not core_ok and len(samples) < max(0, sample_limit):
            reasons = []
            if non_dict:
                reasons.append("non_dict_item")
            if invalid_url_items:
                reasons.append("invalid_url")
            if core_missing:
                reasons.append("missing_core_fields")
            if non_iso_published_at_items:
                reasons.append("non_iso_published_at")
            add_sample(event_id, source_id, ",".join(reasons), core_missing)
        elif temporal_missing and len(samples) < max(0, sample_limit):
            add_sample(event_id, source_id, "missing_published_at", [TEMPORAL_FIELD])
        elif non_iso_published_at_items and len(samples) < max(0, sample_limit):
            add_sample(event_id, source_id, "non_iso_published_at", [TEMPORAL_FIELD])

    scanned = totals["scanned_events"]
    totals["core_complete_pct"] = round(100.0 * totals["core_complete_events"] / scanned, 2) if scanned else 0.0
    totals["dated_complete_pct"] = round(100.0 * totals["dated_complete_events"] / scanned, 2) if scanned else 0.0
    totals["core_missing_items_by_field"] = dict(sorted(totals["core_missing_items_by_field"].items()))
    totals["core_missing_events_by_field"] = dict(sorted(totals["core_missing_events_by_field"].items()))
    for src in sources.values():
        src["core_missing_items_by_field"] = dict(sorted(src["core_missing_items_by_field"].items()))
        src["core_missing_events_by_field"] = dict(sorted(src["core_missing_events_by_field"].items()))
    return {
        "schema": "medradar.phase3.event_evidence_audit.v0_2",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "database": str(path), "read_only": True, "network_reachability_checked": False,
        "core_fields": list(CORE_FIELDS), "temporal_field": TEMPORAL_FIELD,
        "definition": "core_complete = non-empty list of dict items, every core field non-empty, every URL is http(s); dated_complete = core item dicts all carry published_at; non_iso_published_at is reported separately for filled dates not using extended ISO date/datetime form; structural only, not content truth or network re-fetch",
        "totals": totals,
        "by_source": dict(sorted(sources.items())),
        "samples": samples,
        "limitations": [
            "No network reachability or source-page content verification is performed.",
            "Missing published_at is reported separately; never fabricated from first_detected_at or fetch time.",
            "Non-ISO published_at values are counted separately and still count as filled in dated_complete.",
            "A structurally complete evidence item may still cite a changed or inaccurate source.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="event_evidence_audit", description=__doc__)
    ap.add_argument("--db", required=True, help="radar.db path (opened read-only)")
    ap.add_argument("--out", help="optional JSON report destination (DB remains read-only)")
    ap.add_argument("--json", action="store_true", help="print full JSON report")
    ap.add_argument("--sample-limit", type=int, default=10)
    args = ap.parse_args(argv)
    report = audit(args.db, sample_limit=args.sample_limit)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        t = report["totals"]
        print(f"  events {t['scanned_events']} · evidence items {t['evidence_items']} (dict {t['dict_items']}, non-dict {t['non_dict_items']})")
        print(f"  core structurally complete: {t['core_complete_events']}/{t['scanned_events']} ({t['core_complete_pct']}%)")
        print(f"  every evidence item dated: {t['dated_complete_events']}/{t['scanned_events']} ({t['dated_complete_pct']}%) · missing published_at events {t['events_missing_published_at']}")
        print(f"  non-ISO published_at values: {t['non_iso_published_at_items']} item(s) in {t['events_with_non_iso_published_at']} event(s)")
        print(f"  invalid JSON {t['invalid_json_events']} · non-list {t['nonlist_events']} · empty list {t['empty_evidence_events']} · invalid URL events {t['events_with_invalid_url']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
