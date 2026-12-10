"""把行业媒体 RSS 写进 radar.db：每个 feed 一行台账。

    python tools/ops/scan_rss_media.py --store /srv/medradar/data/radar/radar.db

`pubDate` 是真实发布时间，所以这一路能算发现延迟。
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

from medradar.intelligence.events import rss_media  # noqa: E402
from medradar.intelligence.events.schema import dedupe  # noqa: E402
from medradar.radar.records import PROC_PUBLISHED  # noqa: E402
from version_row import canonical_observation_id, insert_version_row  # same directory; these scripts run as files

#: Round 601b. Declared, not inlined: `tools/ops/scan_*.py` are the writers this ledger has to agree with, and
#: the regression test that checks that agreement reads this constant. Line 67 used to pass the literal, which
#: made `media_article` invisible to the check for as long as it has existed — while 24 rows sat in the ledger.
RECORD_TYPE = "media_article"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_observations(store_db: str | Path, source_id: str, events: list, *, run_id: str) -> dict[str, int]:
    if not events:
        return {"inserted": 0, "updated": 0}
    now = _now()
    inserted = updated = 0
    connection = sqlite3.connect(str(store_db), timeout=60)
    try:
        for event in events:
            link = str((event.evidence[0].url if event.evidence else "") or "")
            if not link:
                continue
            payload = json.dumps({"title": event.title, "at": event.source_published_at},
                                 ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(f"{source_id}|{link}|{payload}".encode("utf-8")).hexdigest()
            # Round 721. Identity is `source|record_id`; the payload is the content hash.
            obs_id = canonical_observation_id(source_id, link)
            exists = connection.execute(
                "SELECT observation_id FROM observation WHERE source = ? AND source_record_id = ?",
                (source_id, link),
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
                """INSERT OR IGNORE INTO observation (
                       observation_id, source, source_record_id, record_type, official_identifier, title,
                       source_url, first_observed_at, ingested_at, observation_origin, backfill_reason,
                       discovery_phase, event_at, event_at_precision, published_at, published_at_precision,
                       source_updated_at, source_updated_at_precision, last_checked_at, last_checked_run_id,
                       content_hash, latest_version_id, version_count, observation_status, processing_state)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    obs_id, source_id, link, RECORD_TYPE, None, event.title[:300],
                    link, now, now, "LIVE", None,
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
    parser = argparse.ArgumentParser(prog="scan_rss_media")
    parser.add_argument("--store", default="")
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument("--dry", action="store_true")
    args = parser.parse_args(argv)

    from medradar.intelligence.events.store import EventStore
    from medradar.radar.ledger import ObservationLedger

    # 第 193 轮：把条件请求的缓存目录传下去。三份 feed 都实测支持 304；
    # 重复路径实测 1442 ms → 765 ms（1.9×）。缓存目录从家目录推导，缺目录就退回老行为。
    # 家目录就是雷达数据目录本身；缓存放在它下面的 cache/rss。
    # （第一版写成 `.parent / "data" / "radar" / ...`，拼出 /srv/medradar/data/data/radar/cache/rss，
    #  目录建不出来，写入被 OSError 吞掉——实测 etag 文件数 0。）
    _cache_root = Path(os.environ.get("MEDRADAR_RADAR_DIR", "/srv/medradar/data/radar")) / "cache" / "rss"
    by_feed = rss_media.collect(limit=args.limit, cache_dir=_cache_root)
    total = sum(len(events) for events in by_feed.values())
    print(f"  行业媒体事件 {total} 条（{len(by_feed)} 个 feed）")
    for source_id, events in by_feed.items():
        live = sum(1 for e in events if e.discovery_phase == "live")
        print(f"    {source_id:22s} {len(events):>3} 条 · live {live}")
        for event in events[:2]:
            print(f"      {(event.source_published_at or '')[:16]} [{event.event_type}] {event.title[:60]}")

    if not args.store or args.dry:
        return 0

    for source_id, events in by_feed.items():
        if not events:
            continue
        run_id = f"{source_id}:{_now()}"
        counts = record_observations(args.store, source_id, events, run_id=run_id)
        with EventStore(args.store) as store:
            result = store.upsert_many(dedupe(events), source_id=source_id)
        with ObservationLedger(args.store) as ledger:
            ledger.ensure_source(source_id, label=f"行业媒体 RSS（B 网络）· {source_id}",
                                 adapter_version="events/rss_media.py@176",
                                 cadence_hours=3, access_state="ENABLED",
                                 access_reason="public RSS feed, no key required")
            ledger.note_source_success(source_id, run_id=run_id, observed_update=bool(counts["inserted"]))
        print(f"    {source_id}: 观测 新增 {counts['inserted']} · 事件 新增 {result['inserted']}"
              f" · 更新 {result['updated']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
