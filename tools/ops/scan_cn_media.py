#!/usr/bin/env python3
"""器械之家（qixieke.com）→ 观测 + 事件 + 台账。

    python tools/ops/scan_cn_media.py --dry
    python tools/ops/scan_cn_media.py --limit 40 --store /srv/medradar/data/radar/radar.db

**为什么有这个脚本（2026-12-19 实测）**：`medradar/intelligence/events/cn_media.py` 第 1358 号合入后能从
首页取到 **15 条**中文标题、判出 **5 条**事件（美敦力 CEO 加大并购 / 影像巨头中国区裁员 / 迈瑞最新回应 …），
但**扫描链里没有任何一步调用它**——`deploy/intel/scan_events.sh` 从头到尾没有 cn_media，
`radar.db` 里这条中文媒体车道的事件数因此是 **0**。一个只在你手工 import 时才产出的解析器不是一条来源。

时间口径沿用 `cn_media.py` 的硬规矩：**列表页没有时间**；只有命中交易词的标题才抓正文取日期，
取不到就 `event_date` 留空（精度 `unknown`），**绝不拿今天顶上**——那会把"发现延迟"变成谎言。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import cn_media  # noqa: E402
from medradar.intelligence.events.schema import dedupe  # noqa: E402
from medradar.radar.records import PROC_PUBLISHED  # noqa: E402
from version_row import canonical_observation_id, insert_version_row  # same directory; these scripts run as files

SOURCE_ID = "cn_media_qixieke"
#: 用的是既有的行业媒体类型（`scan_rss_media.py` 也是它，页面标签「媒体报道」已覆盖）——
#: 不要自造一个 `industry_media_article`，那会被台账 `records.RECORD_TYPES` 拒绝，
#: 正是 round 600 里 `procurement_award` 让调度器连续 9.46 h 报错的那种故障。
RECORD_TYPE = "media_article"

#: 详情页链接里的文章号（`detailPage.html?id=3786-142`）。它比整条 URL 稳定：换域名、换协议都不变。
_ARTICLE_ID = re.compile(r"[?&]id=(?P<id>[0-9A-Za-z_\-]+)")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def record_id_for(url: str, title: str) -> str:
    """观测的身份。取得到文章号就用它，取不到退回 URL，再取不到才用标题哈希——绝不丢掉一条线索。"""
    found = _ARTICLE_ID.search(url or "")
    if found:
        return f"qixieke:{found.group('id')}"
    if url:
        return url
    return "title:" + hashlib.sha256(title.encode("utf-8")).hexdigest()[:16]


def record_observations(store_db: str | Path, events: list, *, run_id: str) -> dict[str, int]:
    """把分类命中过的中文媒体线索写进观测层。台账按 observation 计数判定 OPERATIONAL，所以这一步不能省。"""
    if not events:
        return {"inserted": 0, "updated": 0}
    now = _now()
    inserted = updated = 0
    connection = sqlite3.connect(str(store_db), timeout=60)
    try:
        for event in events:
            url = event.evidence[0].url if event.evidence else ""
            identifier = record_id_for(url, event.title)
            payload = json.dumps({"title": event.title, "at": event.source_published_at},
                                 ensure_ascii=False, sort_keys=True)
            digest = hashlib.sha256(f"{SOURCE_ID}|{identifier}|{payload}".encode("utf-8")).hexdigest()
            obs_id = canonical_observation_id(SOURCE_ID, identifier)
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
                """INSERT OR IGNORE INTO observation (
                       observation_id, source, source_record_id, record_type, official_identifier, title,
                       source_url, first_observed_at, ingested_at, observation_origin, backfill_reason,
                       discovery_phase, event_at, event_at_precision, published_at, published_at_precision,
                       source_updated_at, source_updated_at_precision, last_checked_at, last_checked_run_id,
                       content_hash, latest_version_id, version_count, observation_status, processing_state)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    obs_id, SOURCE_ID, identifier, RECORD_TYPE, identifier, event.title[:300],
                    url or None,
                    now, now, "LIVE", None,
                    event.discovery_phase.upper(), event.event_date,
                    "day" if event.event_date else "unknown",
                    event.source_published_at, "day" if event.source_published_at else "unknown",
                    None, "unknown", now, run_id, digest, digest, 1, "ACTIVE", PROC_PUBLISHED,
                ),
            )
            insert_version_row(connection, observation_id=obs_id, digest=digest, captured_at=now, run_id=run_id)
            inserted += 1
        connection.commit()
    finally:
        connection.close()
    return {"inserted": inserted, "updated": updated}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_cn_media")
    parser.add_argument("--store", default="", help="写入 radar.db（幂等）")
    parser.add_argument("--limit", type=int, default=40, help="首页最多取多少条标题")
    parser.add_argument("--no-dates", action="store_true", help="不抓正文取日期（不联网就能跑，日期留空）")
    parser.add_argument("--dry", action="store_true", help="只打印，不写库")
    args = parser.parse_args(argv)

    events, failures = cn_media.collect(limit=args.limit, fetch_dates=not args.no_dates)
    for site_id, why in failures.items():
        print(f"    ! {site_id}：{why}")
    merged = dedupe(events)
    live = sum(1 for event in merged if event.discovery_phase == "live")
    kinds: dict[str, int] = {}
    for event in merged:
        kinds[event.event_type] = kinds.get(event.event_type, 0) + 1
    print(f"  中文行业媒体（器械之家）{len(merged)} 条 · live {live} · 类型 {kinds}")
    print(f"  去重后 {len(merged)} 条")
    for event in sorted(merged, key=lambda e: e.source_published_at or "", reverse=True)[:6]:
        print(f"    {event.event_date or '无日期'} [{event.event_type:<19}] {event.title[:60]}")

    if not args.store or args.dry:
        return 0

    from medradar.intelligence.events.store import EventStore
    from medradar.radar.ledger import ObservationLedger

    run_id = f"{SOURCE_ID}:{_now()}"
    # 全部站点都读不到 ≠ 看过了没有新闻。2026-12-19 实测 qixieke.com 首页返回 **HTTP 404**
    # （站点自己的 ThinkPHP `_STORAGE_WRITE_ERROR_`：`Runtime/Cache/...` 写不进去）。
    # 旧路径在这一天照样调用 note_source_success，于是台账 consecutive_failures=0、
    # last_success_check_at=此刻，链上的 events_scan.jsonl 记 ok=true found=0——
    # 「读不到」被写成「健康」。这正是 DATA_STRATEGY §2c 点名的静默零条。
    unreadable = bool(cn_media.SITES) and all(site_id in failures for site_id in cn_media.SITES)
    # 台账先开：`observation` 表由 ObservationLedger 建（schema 的唯一来源）。先写观测再开台账，
    # 在一个新库上会 `no such table: observation` 崩掉——2026-12-19 在 /tmp 的空库上实测到。
    with ObservationLedger(args.store) as ledger:
        # ensure_source 必须在 note_source_failure 之前：后者只 UPDATE source_state，
        # 没有这一行时连续失败计数会加在一个不存在的源上（新库实测 0 行受影响、失败凭空消失）。
        ledger.ensure_source(SOURCE_ID, label="器械之家（B 网络·中文行业媒体）",
                             adapter_version="events/cn_media.py@1358",
                             cadence_hours=2, access_state="ENABLED",
                             access_reason="qixieke.com homepage list, no key required")
        if failures:
            for site_id, why in failures.items():
                ledger.note_source_failure(SOURCE_ID, run_id=run_id, message=f"{site_id}: {why}")
        if unreadable:
            print(f"  台账: {len(failures)}/{len(cn_media.SITES)} 个站点都没读到 —— 记一次失败，不记成功")
            return 1  # 非零退出：链上的 step 才会把它记成 ok=false / FAILED+1
        observations = record_observations(args.store, merged, run_id=run_id)
        with EventStore(args.store) as store:
            stored = store.upsert_many(merged, source_id=SOURCE_ID)
        print(f"  入库: 新增 {stored['inserted']} · 更新 {stored['updated']}"
              f"   (观测 {observations['inserted']}/{observations['updated']})")
        if failures:
            # 部分失败：读到的那部分照常入库，但不宣称整体成功（不能把 consecutive_failures 清零）。
            ledger.note_source_observed(SOURCE_ID, run_id=run_id)
        else:
            ledger.note_source_success(SOURCE_ID, run_id=run_id,
                                       observed_update=bool(observations["inserted"]))
    if failures:
        print(f"  台账: 已登记 {SOURCE_ID}，{len(failures)} 个站点失败、其余仍有产出")
    else:
        print(f"  台账: 已登记 {SOURCE_ID} 并记一次成功")
    return 0


if __name__ == "__main__":
    sys.exit(main())
