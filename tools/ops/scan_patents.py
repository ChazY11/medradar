"""Promote patent grants into radar.db - observations and events, applicants only.

    python tools/ops/scan_patents.py --store /srv/medradar/data/radar/radar.db \
        --reference-db /srv/medradar/reference_slim.db --limit 400

Read the module docstring of `medradar/intelligence/events/patents_events.py` before changing the assignee filter: 1,366 of the
2,325 assignee rows in the reference store are **search terms**, not owners, and using them would attribute other companies'
patents to ours.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import patents_events  # noqa: E402
from medradar.intelligence.events.schema import dedupe  # noqa: E402
from medradar.radar.records import PROC_PUBLISHED  # noqa: E402
from version_row import canonical_observation_id, insert_version_row  # same directory; these scripts run as files

SOURCE_ID = "uspto_patents"
RECORD_TYPE = "patent_grant"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_observations(store_db: str | Path, events: list[Any], *, run_id: str,
                        source_id: str | None = None,
                        record_type: str | None = None) -> dict[str, int]:
    """Idempotent on the store's own unique key `(source, source_record_id)` - not on a content digest."""
    source = source_id or SOURCE_ID
    kind = record_type or RECORD_TYPE
    if not events:
        return {"inserted": 0, "updated": 0}
    now = _now()
    inserted = updated = skipped = 0
    real = ("applicant",)
    marks = ",".join("?" * len(real))
    connection = sqlite3.connect(str(store_db), timeout=60)
    reference = sqlite3.connect(f"file:/srv/medradar/reference_slim.db?mode=ro", uri=True, timeout=30)
    reference.row_factory = sqlite3.Row
    try:
        for event in events:
            extra = dict(event.extra or {})
            patent_id = str(extra.get("patent_id") or "")
            owner = next((e.name for e in event.entities if e.role == "owner"), "")
            if not patent_id or not owner:
                continue
            record_id = f"{patent_id}:{owner}"
            payload = json.dumps({**extra, "owner": owner, "date": event.event_date},
                                 ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(f"{source}|{record_id}|{payload}".encode("utf-8")).hexdigest()
            # Round 721. Identity is `source|record_id`; the payload is the content hash.
            obs_id = canonical_observation_id(source, record_id)
            exists = connection.execute(
                "SELECT observation_id FROM observation WHERE source = ? AND source_record_id = ?",
                (source, record_id),
            ).fetchone()
            if exists:
                updated += 1
                connection.execute(
                    "UPDATE observation SET last_checked_at = ?, last_checked_run_id = ?, content_hash = ?,"
                    " observation_status = CASE WHEN observation_status = 'removed' THEN 'ACTIVE'"
                    " ELSE observation_status END, published_at = NULL, published_at_precision = 'unknown'"
                    " WHERE observation_id = ?",
                    (now, run_id, digest, exists[0]),
                )
                continue
            written = connection.execute(
                """INSERT OR IGNORE INTO observation (
                       observation_id, source, source_record_id, record_type, official_identifier, title,
                       source_url, first_observed_at, ingested_at, observation_origin, backfill_reason,
                       discovery_phase, event_at, event_at_precision, published_at, published_at_precision,
                       source_updated_at, source_updated_at_precision, last_checked_at, last_checked_run_id,
                       content_hash, latest_version_id, version_count, observation_status, processing_state)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    obs_id, source, record_id, kind, patent_id,
                    (f"{owner} · {patent_id}" + (f" · {event.title}" if event.title else ""))[:300],
                    event.evidence[0].url if event.evidence else None,
                    now, now, "BACKFILLED",
                    "grants existed before we looked; the incremental upstream answers 503",
                    "HISTORICAL_BACKFILL",
                    event.event_date, "date" if event.event_date else "unknown",
                    None, "unknown", None, "unknown", now, run_id,
                    digest, digest, 1, "ACTIVE", PROC_PUBLISHED,
                ),
            )
            # Round 615. `INSERT OR IGNORE` can skip the row, and this counter used to increment anyway:
            # measured 2026-12-10, 「新增 20」 against a table holding zero, because `digest` hashed under a
            # different source than the row's `source` column and every id collided with an existing row.
            if not written:
                skipped += 1
                continue
            # Round 581/582. The two rows the ledger was promised. See tools/ops/version_row.py.
            insert_version_row(
                connection, observation_id=obs_id, digest=digest, captured_at=now,
                run_id=run_id)
            inserted += 1
        connection.commit()
    finally:
        connection.close()
        reference.close()
    return {"inserted": inserted, "updated": updated, "skipped": skipped}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_patents")
    parser.add_argument("--store", default="", help="写入 radar.db（观测 + 事件，幂等）")
    parser.add_argument("--reference-db", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--limit", type=int, default=None,
                        help="optional bounded sample; omit to scan every eligible applicant row")
    parser.add_argument("--since", default="")
    parser.add_argument("--company", default="")
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)

    events = patents_events.collect(args.reference_db, limit=args.limit,
                                   since=args.since or None, company_filter=args.company or None)
    summary = patents_events.summarize(events)
    print(f"  专利事件 {summary['events']} 条 · 权利人 {summary['owners']} 家 · 最新授权日 {summary['newest']}")
    for event in events[:5]:
        who = next((e.name for e in event.entities if e.role == "owner"), "")
        print(f"    {event.event_date or '无日期'} [{event.event_type}] {who[:30]} · {event.title[:56]}")

    if not args.store or args.dry:
        return 0

    from medradar.intelligence.events.store import EventStore

    run_id = f"{SOURCE_ID}:{_now()}"
    counts = record_observations(args.store, events, run_id=run_id)
    print(f"  观测层: 新增 {counts['inserted']} · 已存在 {counts['updated']}")
    merged = dedupe(events)
    with EventStore(args.store) as store:
        result = store.upsert_many(merged, source_id=SOURCE_ID)
        print(f"  事件层: 新增 {result['inserted']} · 更新 {result['updated']}")
        # 重要性是**事件的分类**，不是累积的证据：`upsert` 用 max() 保住历史高分（对置信度是对的，
        # 因为证据是在累加），但对一个按档位重算的先验就成了"旧值永久生效"。
        # 实测（第 163 轮）：重新生成后 unverified 一档仍是 0.30，而我给的是 0.15。
        # 这里显式纠正本车道自己的事件，不动 store 的通用语义。
        fixed = 0
        for event in merged:
            changed = store.connection.execute(
                "UPDATE intel_event SET importance = ? WHERE event_id = ? AND importance != ?",
                (event.importance, event.event_id, event.importance),
            ).rowcount
            fixed += changed
        store.connection.commit()
        if fixed:
            print(f"  重要性按档位纠正: {fixed} 条")

    from medradar.radar.ledger import ObservationLedger

    with ObservationLedger(args.store) as ledger:
        ledger.ensure_source(SOURCE_ID, label="USPTO/Google Patents 授权（E 知识产权）",
                             adapter_version="events/patents_events.py@163-full-window",
                             cadence_hours=24, access_state="ENABLED",
                             access_reason="bulk patent table; incremental upstream currently 503")
        ledger.note_source_success(SOURCE_ID, run_id=run_id, observed_update=bool(counts["inserted"]))
    print(f"  台账: 已登记 {SOURCE_ID} 并记一次成功")
    return 0


if __name__ == "__main__":
    sys.exit(main())
