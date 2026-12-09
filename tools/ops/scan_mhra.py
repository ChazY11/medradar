"""Promote MHRA safety alerts into radar.db - observations and events.

    python tools/ops/scan_mhra.py --store /srv/medradar/data/radar/radar.db --days 14 --limit 50

See `medradar/intelligence/events/mhra.py` for why this lane can honestly report a discovery latency while USAspending and patent
grants cannot: GOV.UK returns the publication timestamp, not a snapshot date.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import mhra  # noqa: E402
from medradar.intelligence.events.schema import dedupe  # noqa: E402
from medradar.radar.records import PROC_PUBLISHED  # noqa: E402
from version_row import insert_version_row  # same directory; these scripts run as files

SOURCE_ID = "mhra_alerts"
RECORD_TYPE = "medical_safety_alert"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_observations(store_db: str | Path, events: list, *, run_id: str) -> dict[str, int]:
    if not events:
        return {"inserted": 0, "updated": 0}
    now = _now()
    inserted = updated = 0
    connection = sqlite3.connect(str(store_db), timeout=60)
    try:
        for event in events:
            link = str((event.extra or {}).get("govuk_link") or "").strip()
            if not link:
                continue
            payload = json.dumps({"link": link, "title": event.title, "at": event.source_published_at},
                                 ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(f"{SOURCE_ID}|{link}|{payload}".encode("utf-8")).hexdigest()
            exists = connection.execute(
                "SELECT observation_id FROM observation WHERE source = ? AND source_record_id = ?",
                (SOURCE_ID, link),
            ).fetchone()
            if exists:
                updated += 1
                connection.execute(
                    "UPDATE observation SET last_checked_at = ?, last_checked_run_id = ?, content_hash = ?,"
                    " observation_status = CASE WHEN observation_status = 'removed' THEN 'ACTIVE'"
                    " ELSE observation_status END WHERE observation_id = ?",
                    (now, run_id, digest, exists[0]),
                )
                continue
            connection.execute(
                """INSERT INTO observation (
                       observation_id, source, source_record_id, record_type, official_identifier, title,
                       source_url, first_observed_at, ingested_at, observation_origin, backfill_reason,
                       discovery_phase, event_at, event_at_precision, published_at, published_at_precision,
                       source_updated_at, source_updated_at_precision, last_checked_at, last_checked_run_id,
                       content_hash, latest_version_id, version_count, observation_status, processing_state)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    digest[:32], SOURCE_ID, link, RECORD_TYPE, None, event.title[:300],
                    (event.evidence[0].url if event.evidence else None),
                    now, now, "LIVE",
                    None,
                    event.discovery_phase.upper(), event.event_date,
                    "date" if event.event_date else "unknown",
                    event.source_published_at, "date" if event.source_published_at else "unknown",
                    None, "unknown", now, run_id, digest, digest, 1, "ACTIVE", PROC_PUBLISHED,
                ),
            )
            # Round 581. The version row the ledger was promised. See tools/ops/version_row.py.
            insert_version_row(
                connection, observation_id=digest[:32], version_id=digest, captured_at=now,
                run_id=run_id, source_id=SOURCE_ID,
                record={"title": event.title[:300], "url": link,
                        "source_record_id": link, "source": SOURCE_ID,
                        "event_date": event.event_date,
                        "source_published_at": event.source_published_at,
                        "discovery_phase": event.discovery_phase.upper()})
            inserted += 1
        connection.commit()
    finally:
        connection.close()
    return {"inserted": inserted, "updated": updated}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_mhra")
    parser.add_argument("--store", default="")
    parser.add_argument("--days", type=int, default=14)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--query", default="device")
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)

    events = mhra.collect(days=args.days, limit=args.limit, query=args.query)
    live = sum(1 for event in events if event.discovery_phase == "live")
    print(f"  MHRA 通告 {len(events)} 条 · 其中 live（48 小时内）{live} 条")
    for event in events[:5]:
        print(f"    {event.event_date or '无日期'} [{event.event_type}] {event.title[:70]}")

    if not args.store or args.dry:
        return 0

    from medradar.intelligence.events.store import EventStore

    run_id = f"{SOURCE_ID}:{_now()}"
    counts = record_observations(args.store, events, run_id=run_id)
    print(f"  观测层: 新增 {counts['inserted']} · 已存在 {counts['updated']}")
    with EventStore(args.store) as store:
        result = store.upsert_many(dedupe(events), source_id=SOURCE_ID)
        print(f"  事件层: 新增 {result['inserted']} · 更新 {result['updated']}")
        samples = store.latency_hours(phase="live")
        if samples:
            print(f"    live 延迟中位 {samples[len(samples)//2]:.1f} 小时 · 样本 {len(samples)}")

    from medradar.radar.ledger import ObservationLedger

    with ObservationLedger(args.store) as ledger:
        ledger.ensure_source(SOURCE_ID, label="MHRA 医疗器械安全通告（C 网络·非美国）",
                             adapter_version="events/mhra.py@170",
                             cadence_hours=12, access_state="ENABLED",
                             access_reason="GOV.UK search API, no key required")
        ledger.note_source_success(SOURCE_ID, run_id=run_id, observed_update=bool(counts["inserted"]))
    print(f"  台账: 已登记 {SOURCE_ID} 并记一次成功")
    return 0


if __name__ == "__main__":
    sys.exit(main())
