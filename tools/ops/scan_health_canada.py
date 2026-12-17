"""Promote Health Canada medical-device recalls into radar.db.

    python tools/ops/scan_health_canada.py --store /srv/medradar/data/radar/radar.db --days 180

The open-data file is 16 MB and holds 34,488 records (6,804 of them medical devices, 1991 → today); `--days` decides how much of that
becomes observations and events. See `medradar/intelligence/events/health_canada.py` for why the filter is `Category` and not the
word "device".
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

from medradar.intelligence.events import health_canada  # noqa: E402
from medradar.intelligence.events.schema import dedupe  # noqa: E402
from medradar.radar.records import PROC_PUBLISHED  # noqa: E402
from version_row import canonical_observation_id, insert_version_row  # same directory; these scripts run as files

SOURCE_ID = "health_canada"
RECORD_TYPE = "device_recall"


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
            nid = str((event.extra or {}).get("nid") or "").strip()
            if not nid:
                continue
            record_id = f"NID:{nid}"
            payload = json.dumps({"title": event.title, "at": event.source_published_at},
                                 ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(f"{SOURCE_ID}|{record_id}|{payload}".encode("utf-8")).hexdigest()
            # Round 721. Identity is `source|record_id`; the payload is the content hash.
            obs_id = canonical_observation_id(SOURCE_ID, record_id)
            exists = connection.execute(
                "SELECT observation_id FROM observation WHERE source = ? AND source_record_id = ?",
                (SOURCE_ID, record_id),
            ).fetchone()
            if exists:
                updated += 1
                connection.execute(
                    "UPDATE observation SET last_checked_at = ?, last_checked_run_id = ?, content_hash = ?,"
                    " published_at = ?, observation_status = CASE WHEN observation_status = 'removed'"
                    " THEN 'ACTIVE' ELSE observation_status END WHERE observation_id = ?",
                    (now, run_id, digest, event.source_published_at, exists[0]),
                )
                continue
            connection.execute(
                """INSERT OR IGNORE INTO observation (
                       observation_id, source, source_record_id, record_type, official_identifier, title,
                       source_url, first_observed_at, ingested_at, observation_origin, backfill_reason,
                       discovery_phase, event_at, event_at_precision, published_at, published_at_precision,
                       source_updated_at, source_updated_at_precision, last_checked_at, last_checked_run_id,
                       content_hash, latest_version_id, version_count, observation_status, processing_state)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    obs_id, SOURCE_ID, record_id, RECORD_TYPE, nid, event.title[:300],
                    (event.evidence[0].url if event.evidence else None),
                    now, now, "LIVE", None,
                    event.discovery_phase.upper(), event.event_date,
                    "date" if event.event_date else "unknown",
                    event.source_published_at, "date" if event.source_published_at else "unknown",
                    None, "unknown", now, run_id, digest, digest, 1, "ACTIVE", PROC_PUBLISHED,
                ),
            )
            # Round 581/582. The two rows the ledger was promised. See tools/ops/version_row.py.
            insert_version_row(
                connection, observation_id=obs_id, digest=digest, captured_at=now,
                run_id=run_id)
            inserted += 1
        connection.commit()
    finally:
        connection.close()
    return {"inserted": inserted, "updated": updated}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_health_canada")
    parser.add_argument("--store", default="")
    parser.add_argument("--days", type=int, default=180)
    parser.add_argument("--limit", type=int, default=0, help="0 = 不限（这个文件本身就是全量窗口）")
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--cache", default="/srv/medradar/data/radar/cache/health_canada.json",
                        help="16 MB 的开放数据文件；扫描链每两小时跑一次，必须缓存")
    parser.add_argument("--cache-hours", type=float, default=6.0)
    args = parser.parse_args(argv)

    cache = Path(args.cache) if args.cache else None
    events = health_canada.collect(days=args.days, cache_path=cache, max_age_hours=args.cache_hours)
    if args.limit:
        events = events[: args.limit]
    live = sum(1 for event in events if event.discovery_phase == "live")
    archived = sum(1 for event in events if (event.extra or {}).get("archived"))
    print(f"  Health Canada 器械召回 {len(events)} 条（{args.days} 天窗口）· live {live} · 已归档 {archived}")
    # scan_events.sh's `step` parser reads found from `合计 N 命中` (or `去重后 N 条`).
    # Without this line the ledger recorded found=0 for a scan that returned 2 events.
    print(f"  合计 {len(events)} 命中")
    for event in sorted(events, key=lambda e: e.event_date or "", reverse=True)[:5]:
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

    from medradar.radar.ledger import ObservationLedger

    with ObservationLedger(args.store) as ledger:
        ledger.ensure_source(SOURCE_ID, label="Health Canada 器械召回（C 网络·加拿大）",
                             adapter_version="events/health_canada.py@171",
                             cadence_hours=24, access_state="ENABLED",
                             access_reason="open data JSON file, no key required")
        ledger.note_source_success(SOURCE_ID, run_id=run_id, observed_update=bool(counts["inserted"]))
    print(f"  台账: 已登记 {SOURCE_ID} 并记一次成功")
    return 0


if __name__ == "__main__":
    sys.exit(main())
