"""把巨潮（A 股）公告写进 radar.db —— 观测 + 事件 + 台账。

    python tools/ops/scan_cninfo.py --store /srv/medradar/data/radar/radar.db --days 30 --limit 30

只看标题里真的出现器械词的公告；只在正文提到的不收（`searchkey` 是全站检索，不是行业过滤）。
"""

from __future__ import annotations

import argparse
import os
import hashlib
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import cninfo  # noqa: E402
from medradar.intelligence.events.schema import dedupe  # noqa: E402
from medradar.radar.records import PROC_PUBLISHED  # noqa: E402
from version_row import insert_version_row  # same directory; these scripts run as files

SOURCE_ID = "cninfo_announcements"
RECORD_TYPE = "exchange_announcement"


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
            identifier = str((event.extra or {}).get("announcement_id") or "").strip()
            if not identifier:
                continue
            payload = json.dumps({"title": event.title, "at": event.source_published_at},
                                 ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(f"{SOURCE_ID}|{identifier}|{payload}".encode("utf-8")).hexdigest()
            exists = connection.execute(
                "SELECT observation_id FROM observation WHERE source = ? AND source_record_id = ?",
                (SOURCE_ID, identifier),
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
                    digest[:32], SOURCE_ID, identifier, RECORD_TYPE, identifier, event.title[:300],
                    (event.evidence[0].url if event.evidence else None),
                    now, now, "LIVE", None,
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
                record={"source": SOURCE_ID, "title": event.title[:300],
                        "event_date": event.event_date,
                        "source_published_at": event.source_published_at,
                        "discovery_phase": event.discovery_phase.upper()})
            inserted += 1
        connection.commit()
    finally:
        connection.close()
    return {"inserted": inserted, "updated": updated}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_cninfo")
    parser.add_argument("--store", default="")
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--pages", type=int, default=3, help="每页 30 条，长窗口要翻页")
    parser.add_argument("--company-every", type=int, default=3,
                        help="公司名单每 N 轮跑一次（实测 60 天窗口无净增，却占三分之二时间）")
    parser.add_argument("--workers", type=int, default=10,
                        help="有界并发；巨潮对单 IP 有节流，压到 6 且不重试")

    args = parser.parse_args(argv)

    events = cninfo.collect(days=args.days, limit=args.limit, max_pages=args.pages,
                            workers=args.workers,
                            company_every=args.company_every,
                            cadence_path=(Path(os.environ.get("MEDRADAR_RADAR_DIR", "/srv/medradar/data/radar"))
                                          / "cache" / "cadence.json"))
    if cninfo.LAST_CADENCE_NOTE:
        print(f"  {cninfo.LAST_CADENCE_NOTE}")
    live = sum(1 for e in events if e.discovery_phase == "live")
    kinds: dict[str, int] = {}
    for event in events:
        kinds[event.event_type] = kinds.get(event.event_type, 0) + 1
    print(f"  巨潮器械公告 {len(events)} 条（{args.days} 天）· live {live} · 类型 {kinds}")
    for event in sorted(events, key=lambda e: e.source_published_at or "", reverse=True)[:6]:
        print(f"    {(event.source_published_at or '')[:16]} [{event.event_type}] {event.title[:64]}")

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
        ledger.ensure_source(SOURCE_ID, label="巨潮资讯网 A 股公告（A 网络·中国）",
                             adapter_version="events/cninfo.py@174",
                             cadence_hours=6, access_state="ENABLED",
                             access_reason="cninfo full-text announcement query, no key required")
        ledger.note_source_success(SOURCE_ID, run_id=run_id, observed_update=bool(counts["inserted"]))
    print(f"  台账: 已登记 {SOURCE_ID} 并记一次成功")
    return 0


if __name__ == "__main__":
    sys.exit(main())
    if cninfo.LAST_CADENCE_NOTE:
        print(f"  {cninfo.LAST_CADENCE_NOTE}")
