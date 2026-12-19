#!/usr/bin/env python3
"""线索车道 RSS → 线索事件 → 事件库。**两条登记表，一个扫描器**：

* 行业媒体（`news_rss.FEEDS`，证据 `source_type=media_rss`）——报道「别人已经披露的事」；
* 企业自己的新闻中心（`company_ir.FEEDS`，证据 `source_type=company_ir`）——第一条披露本身。

用法：
    python tools/ops/scan_news_leads.py --store /srv/medradar/data/radar/radar.db
    python tools/ops/scan_news_leads.py --dry          # 只看抽到哪些线索

为什么两条登记表共用一个扫描器：第二条只用同一个解析器与同一张动词表，另写一份只会是第二份会悄悄漂移的实现
（`company_ir.py` 的模块注释里写了同样的理由）。`source_id` 分别是 `news_*` 与 `ir_*`，账本与延迟统计仍分得开。

线索与事实的区别写在 schema 里：两边的置信度上限都是 0.5，且 `event_date` 是**披露日**而不是交易发生日。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import company_ir, news_rss  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402


def tally(bucket: dict[str, int], outcome: str) -> dict[str, int]:
    """把 `EventStore.upsert` 的返回值计进桶里，**不假设只有两种结果**。

    第 313 轮实测（生产）：`upsert` 除了 `inserted` / `updated` 还会返回 `verified`
    （内容没变、只推 `last_verified_at`）。原代码写死 `{"inserted": 0, "updated": 0}` 再
    `bucket[counts] += 1`，于是一条"已存在且未变"的新闻就抛 `KeyError: 'verified'`——
    整个 leads 车道 `ok=False`，而账本里只留 `found=0`，看不出是崩了。
    """
    bucket[outcome] = bucket.get(outcome, 0) + 1
    return bucket


def collect_all() -> tuple[list, dict[str, str]]:
    """两条线索登记表一起收，失败原因合并成一个字典。

    合并而不是二选一：只跑 `news_rss` 的版本会让企业新闻中心「配了地址、从没跑过」，账本里看不出这一路存在。
    一个登记表整条挂掉不影响另一条——失败原因照实写在 `failures` 里，不当作覆盖。
    """
    events, failures = news_rss.collect()
    ir_events, ir_failures = company_ir.collect()
    return events + ir_events, {**failures, **ir_failures}


def split_registries(events: list) -> tuple[int, int]:
    """（行业媒体条数, 企业新闻中心条数）。按 `source_id` 分，不另记标记键。

    跑这一行的目的是让「企业这一路到底有没有出东西」看得见：0 条和没跑长一个样，所以数字必须打出来。
    分法问 `company_ir.is_company_ir()`（即 `ir_*` 是否在 `company_ir.FEEDS` 里），与证据的
    `source_type` 同源，不会和登记表漂移。
    """
    ir = sum(1 for event in events if company_ir.is_company_ir(event.extra.get("feed")))
    return len(events) - ir, ir


def describe(bucket: dict[str, int]) -> str:
    """按实际出现的结果拼一句话，顺序固定（新增 → 更新 → 其他）。"""
    order = ["inserted", "updated", "verified"]
    parts = [f"{name} {bucket[name]}" for name in order if bucket.get(name)]
    parts += [f"{name} {value}" for name, value in sorted(bucket.items()) if name not in order and value]
    return " · ".join(parts) or "无变化"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_news_leads")
    parser.add_argument("--store", default="", help="写入 radar.db（跨运行幂等）")
    parser.add_argument("--dry", action="store_true", help="只打印，不写库")
    args = parser.parse_args(argv)

    events, failures = collect_all()
    media_count, ir_count = split_registries(events)
    print(f"  取到线索 {len(events)} 条（行业媒体 {media_count} · 企业新闻中心 {ir_count}）")
    for source_id, why in failures.items():
        print(f"    ! {source_id} 不可用：{why}")

    merged = link_deal_states(dedupe(events))
    print(f"  去重 + 状态合并后 {len(merged)} 条")
    for event in sorted(merged, key=lambda e: (e.source_published_at or ""), reverse=True)[:12]:
        names = " → ".join(f"{e.name}" for e in event.entities)
        print(f"    {(event.source_published_at or '')[:10]} [{event.status:<9}] {event.event_type:<14} {names[:62]}")
        print(f"        {event.title[:96]}")
        print(f"        {event.evidence[0].url[:96]}")

    if args.store and not args.dry:
        from medradar.intelligence.events.store import EventStore

        with EventStore(args.store) as store:
            by_source: dict[str, dict[str, int]] = {}
            for event in merged:
                source_id = str(event.extra.get("feed") or "news_unknown")
                tally(by_source.setdefault(source_id, {}), store.upsert(event, source_id=source_id))
            print(f"  事件库 {args.store}:")
            for source_id, counts in sorted(by_source.items()):
                print(f"    {source_id:<22} {describe(counts)}")
            live = store.latency_hours(phase="live")
            if live:
                print(f"    live 延迟中位 {live[len(live)//2]:.1f} 小时 · 样本 {len(live)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
