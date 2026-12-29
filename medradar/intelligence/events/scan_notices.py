"""Scheduled field safety listings. Dry unless a store is specified.

python -m medradar.intelligence.events.scan_notices bfarm_fsn --days 21
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from medradar.radar.ledger import ObservationLedger
from medradar.radar.records import MappingResult, PROC_PUBLISHED, RUN_FAILED, RUN_OK, RawRecord

from .field_notices import LABELS, Notice, collect, fetch
from .store import EventStore
from .window import phase_of_hours

VERSION = "field_notices/v1"


def reconcile(rows: list[Notice], previous: dict | None, now: datetime):
    """Language editions can age out of the feed independently. Do not lose the earlier publication."""
    editions = {r["language"]: Notice(**r) for r in (previous or {}).get("editions", [])}
    for row in sorted(rows, key=lambda n: n.published):
        editions[row.language] = row
    ordered = sorted(editions.values(), key=lambda n: (n.published, n.language != "en"))
    first = ordered[0]
    event = first.event(now=now)
    for edition in ordered[1:]:
        event.evidence.extend(edition.event(now=now).evidence)
    # Registry metadata only. A change to a link, product or status is a new version;
    # retrieving the same references again is not.
    record = RawRecord(
        source=first.source, source_record_id=first.reference, record_type="medical_safety_alert",
        official_identifier=first.reference, title=event.title, url=first.url,
        published_at=first.published, published_at_precision="datetime" if "T" in first.published else "date",
        payload={"editions": [n.payload() for n in ordered]},
        extra={"identifiers": [(first.source.upper(), first.reference)]},
    )
    return record, event


def scan(source: str, *, days: int, db: Path | None = None, get=fetch, now=None) -> Counter:
    now = now or datetime.now(timezone.utc)

    def read():
        grouped = defaultdict(list)
        for notice in collect(source, days=days, now=now, get=get):
            grouped[notice.key].append(notice)
        return grouped

    if db is None:
        groups = read()
        for rows in groups.values():
            reconcile(rows, None, now)
        return Counter(found=len(groups), editions=sum(map(len, groups.values())))
    # Use the same ledger, versions, identifier index and event protocol as the rest
    # of the site. Network calls hold no write transaction. A failed parse is a
    # failed scan, not a silent success with zero records.
    with ObservationLedger(db) as ledger:
        ledger.ensure_source(source, label=LABELS[source] + " · 器械安全通告", adapter_version=VERSION,
                             cadence_hours=2, access_state="ENABLED", access_reason="public regulator listing")
        run_id = ledger.start_run(source, trigger="scheduled", adapter_version=VERSION)
        counts = Counter()
        try:
            groups = read()
            counts["found"] = len(groups)
            with EventStore(db) as events:
                for rows in groups.values():
                    counts["editions"] += len(rows)
                    old = ledger.one(
                        "SELECT v.payload,o.processing_state FROM observation o JOIN observation_version v"
                        " ON v.version_id=o.latest_version_id WHERE o.source=? AND o.source_record_id=?",
                        (source, rows[0].reference))
                    record, event = reconcile(rows, json.loads(old["payload"]) if old else None, now)
                    outcome = ledger.record_observation(record, MappingResult(), run_id=run_id,
                                                        adapter_version=VERSION, seen_at=event.first_detected_at)
                    counts["observations_" + outcome.state.lower()] += 1
                    if outcome.first_observed_at:
                        # Recover from interruption between the two idempotent writes.
                        event.first_detected_at = outcome.first_observed_at
                        seen = datetime.fromisoformat(outcome.first_observed_at.replace("Z", "+00:00"))
                        published = datetime.fromisoformat(record.published_at).replace(tzinfo=timezone.utc)
                        hours = (seen - published).total_seconds() / 3600
                        event.discovery_phase = phase_of_hours(hours) if hours >= 0 else "backfill"
                    counts[events.upsert(event, source_id=source)] += 1
                    if not old or outcome.is_updated or old["processing_state"] != PROC_PUBLISHED:
                        ledger.set_processing_state(record.observation_id, PROC_PUBLISHED)
        except Exception as exc:
            problem = f"{type(exc).__name__}: {str(exc)[:200]}"
            ledger.finish_run(run_id, status=RUN_FAILED, counters=counts, errors=[{"message": problem}])
            ledger.note_source_failure(source, run_id=run_id, message=problem)
            raise
        ledger.finish_run(run_id, status=RUN_OK, counters=counts)
        ledger.note_source_success(source, run_id=run_id, observed_update=bool(counts["inserted"] or counts["updated"]))
        return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=sorted(LABELS))
    # Some first-party regulators publish device decisions sparsely: ANSM category 94's whole
    # public archive was 47 notices over 2017-2026 (measured 2026-12-29), far outside 21 days.
    # Keep the 21-day default for weekly feeds; allow a long explicit window for ANSM.
    parser.add_argument("--days", type=int, default=21, choices=range(1, 3651))
    parser.add_argument("--store", type=Path)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args()
    db = None if args.dry else args.store
    if db is not None and not db.is_file():
        parser.error("expected an existing radar ledger")
    counts = scan(args.source, days=args.days, db=db)
    print(f"{args.source} · 列表条目 {counts['editions']} · 去重后 {counts['found']} 条")
    if db:
        print(f"  新增 {counts['inserted']} · 更新 {counts['updated']} · 复核 {counts['verified']}")
    else:
        print("  只读演练，未写入")


if __name__ == "__main__":
    main()
