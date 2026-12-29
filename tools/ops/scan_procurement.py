"""Record USAspending awards as observations, then let the events layer conclude from them.

    python tools/ops/scan_procurement.py --store ... --intel-db ...

Why both layers
---------------
The source registry decides "is this source alive" from `observation`, and "did it produce intelligence" from
`intel_event`. A writer that only inserts events makes a live source look empty (measured: the registry reported
F 产业活动 空白 while 138 procurement events sat in `intel_event`). The two layers also mean different things:
an observation is *what the source said*, an event is *what we concluded*.

Truthfulness rules this module keeps
------------------------------------
* `observation_origin=BACKFILLED` and `discovery_phase=HISTORICAL_BACKFILL`: USAspending is a current snapshot, so we
  went looking after the fact. Recording it as live would corrupt the latency metric.
* `event_at` is the performance period start, from a named field (`period_start`), not an invented award date.
* Idempotent: the observation id and content hash are derived from the award id and its payload, so a re-run updates
  instead of duplicating.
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

from medradar.intelligence.events import procurement  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402
from medradar.radar.records import PROC_PUBLISHED  # noqa: E402
from version_row import canonical_observation_id, insert_version_row  # same directory; these scripts run as files

SOURCE_ID = "usaspending_procurement"
RECORD_TYPE = "procurement_award"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _rows(db: str | Path, *, limit: int, since: str | None) -> list[dict[str, Any]]:
    return procurement._rows(db, limit=limit, since=since)  # noqa: SLF001 - same module family


def record_observations(store_db: str | Path, rows: list[dict[str, Any]], *, run_id: str) -> dict[str, int]:
    """Idempotently record the raw awards. Same award id + same payload = same observation."""
    if not rows:
        return {"inserted": 0, "updated": 0}
    now = _now()
    inserted = updated = 0
    connection = sqlite3.connect(str(store_db), timeout=60)
    try:
        for row in rows:
            award = str(row.get("procurement_id") or "").strip()
            if not award:
                continue
            payload = json.dumps(row, ensure_ascii=False, sort_keys=True, default=str)
            digest = hashlib.sha256(f"{SOURCE_ID}|{award}|{payload}".encode("utf-8")).hexdigest()
            # Round 721. Identity is `source|record_id`; the payload is the content hash.
            obs_id = canonical_observation_id(SOURCE_ID, award)
            # 幂等的键是**库自己的唯一键** `(source, source_record_id)`，不是内容摘要。
            # 实测（第 161 轮）：采集器重跑后同一笔中标的金额/字段可能变，摘要随之变化，于是按摘要找不到旧行，
            # 插入时撞上 UNIQUE 约束——`INTEGRITY ERROR: observation.source, observation.source_record_id`。
            exists = connection.execute(
                "SELECT observation_id FROM observation WHERE source = ? AND source_record_id = ?",
                (SOURCE_ID, award),
            ).fetchone()
            if exists:
                updated += 1
                # 源仍然报告这笔中标 → 观测回到 active。**不跳过**：跳过会让一条被标记 removed 的记录永远停在
                # removed，而事实是它再次被看到。同时把 published_at 纠正为 unknown——第一版写进去的采集时刻是错的，
                # 而"修正一条已存在的错误"必须发生在重跑里，否则错误会一直躺着。
                connection.execute(
                    "UPDATE observation SET last_checked_at = ?, last_checked_run_id = ?, content_hash = ?,"
                    " observation_status = CASE WHEN observation_status = 'removed' THEN 'ACTIVE'"
                    " ELSE observation_status END,"
                    " published_at = NULL, published_at_precision = 'unknown'"
                    " WHERE observation_id = ?",
                    (now, run_id, digest, exists[0]),
                )
                continue
            period_start = str(row.get("period_start") or "")[:10] or None
            # **不要把采集时刻当作公开发布时刻。** 第一版这么干，结果是 300 条样本的延迟全部恰好 12 小时
            # （`available_at` 是"我们取到这份快照的那天"，对每一行都相同），而中标的履约期跨 2020–2026——
            # 一个对每行都一样、又不可能相同的数，就是"一个数在对错的题目上"。
            # USAspending 不暴露合同首次公开的时间，所以这一列只能是 unknown，让延迟指标如实说"说不了"。
            connection.execute(
                """INSERT OR IGNORE INTO observation (
                       observation_id, source, source_record_id, record_type, official_identifier, title,
                       source_url, first_observed_at, ingested_at, observation_origin, backfill_reason,
                       discovery_phase, event_at, event_at_precision, published_at, published_at_precision,
                       source_updated_at, source_updated_at_precision, last_checked_at, last_checked_run_id,
                       content_hash, latest_version_id, version_count, observation_status, processing_state)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    # 第 324 轮实测（生产）：这里写的是 `observation_id`，而变量在第 66 行叫 `obs_id`
                    # —— 一次重命名漏了这一处，于是每次采集都 `NameError`，整条采购车道 9.7 小时没有成功过，
                    # 而 `|| true` 把它吞成一行 `ok: false`。变量名必须与第 66 行一致。
                    obs_id, SOURCE_ID, award, RECORD_TYPE, award,
                    (f"{row.get('supplier')} · {row.get('buyer')} · ${float(row.get('contract_value') or 0):,.0f}")[:300],
                    row.get("source_url"), now, now, "BACKFILLED",
                    "USAspending is a current snapshot: the award existed before we looked",
                    "HISTORICAL_BACKFILL",
                    period_start, "date" if period_start else "unknown",
                    None, "unknown",
                    None, "unknown", now, run_id,
                    digest, digest, 1, "ACTIVE",
                    # processing_state 也是 NOT NULL：观测写入后要进处理队列，这里明确标成已处理，
                    # 而不是让下游以为还有 1,082 条待处理。
                    PROC_PUBLISHED,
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
    parser = argparse.ArgumentParser(prog="scan_procurement")
    parser.add_argument("--store", default="", help="写入 radar.db（观测 + 事件，幂等）")
    parser.add_argument("--intel-db", default="/srv/medradar/data/radar/data/medradar.sqlite",
                        help="采集器写的库（只读打开）")
    parser.add_argument("--limit", type=int, default=None,
                        help="optional bounded sample; omit to scan every eligible award")
    parser.add_argument("--since", default="", help="只看该日期之后开始的合同（YYYY-MM-DD）")
    parser.add_argument("--dry", action="store_true", help="只打印")
    args = parser.parse_args(argv)

    rows = _rows(args.intel_db, limit=args.limit, since=args.since or None)
    events = procurement.collect(args.intel_db, limit=args.limit, since=args.since or None)
    summary = procurement.summarize(events)
    print(f"  采购 {len(rows)} 条 · 事件 {summary['events']} 条 · 承诺额合计 ${summary['obligation_usd']:,.0f} · "
          f"最大单笔 ${summary['largest']:,.0f} · 供应商 {summary['suppliers']} 家")
    for event in events[:5]:
        who = next((e.name for e in event.entities if e.role == "supplier"), "")
        print(f"    {event.event_date or '无日期'} [{event.event_type}] 重要性 {event.importance:.1f} · "
              f"{who[:30]} · {event.title[:60]}")

    if not args.store or args.dry:
        return 0

    from medradar.intelligence.events.store import EventStore

    run_id = f"{SOURCE_ID}:{_now()}"
    counts = record_observations(args.store, rows, run_id=run_id)
    print(f"  观测层 {args.store}: 新增 {counts['inserted']} · 已存在 {counts['updated']}")

    merged = link_deal_states(dedupe(events))
    with EventStore(args.store) as store:
        result = store.upsert_many(merged, source_id=SOURCE_ID)
        print(f"  事件层: 新增 {result['inserted']} · 更新 {result['updated']}")

    # 台账也要知道这个源存在：`source_state` 是 `tools/ops/source_registry.py` 枚举来源的唯一入口，
    # 只写观测和事件而不登记，账上这一行就不会出现，F 网络会继续显示空白——那正是第 159 轮之前的状态。
    from medradar.radar.ledger import ObservationLedger

    with ObservationLedger(args.store) as ledger:
        ledger.ensure_source(SOURCE_ID, label="USAspending 联邦采购合同（F 产业活动）",
                             adapter_version="events/procurement.py@160-full-window",
                             cadence_hours=24, access_state="ENABLED",
                             access_reason="public API, no key required")
        ledger.note_source_success(SOURCE_ID, run_id=run_id, observed_update=bool(counts["inserted"]))
    print(f"  台账: 已登记 {SOURCE_ID} 并记一次成功")
    print("    全部 backfill：USAspending 是当前快照，这一路不计入 live 延迟")
    return 0


if __name__ == "__main__":
    sys.exit(main())
