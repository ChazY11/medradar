#!/usr/bin/env python3
"""监管增量 → 事件库。

用法：
    python tools/ops/scan_regulatory.py --dry
    python tools/ops/scan_regulatory.py --store /srv/medradar/data/radar/radar.db

会打印每张表的**实际窗口**与**数据前沿**：openFDA 的数据比系统时钟落后几天，"最近 7 天"经常是空的，
把窗口放宽到有数据为止，并如实报出前沿——不假装新鲜。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import regulatory  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_regulatory")
    parser.add_argument("--store", default="", help="写入 radar.db（幂等）")
    parser.add_argument("--days", type=int, default=7, help="首选窗口；无数据自动放宽")
    parser.add_argument("--limit", type=int, default=50, help="每张表最多取多少条")
    parser.add_argument("--dry", action="store_true", help="只打印")
    args = parser.parse_args(argv)

    events, windows = regulatory.collect(days=args.days, limit=args.limit)
    print("  各表的窗口与数据前沿:")
    for window in windows:
        frontier = window.frontier or "（无记录）"
        print(f"    {window.endpoint:<8} 窗口 {window.window_days:>3} 天 · 取到 {len(window.rows):>3} 条 · 最新 {frontier}")

    merged = link_deal_states(dedupe(events))
    print(f"  事件 {len(events)} 条 → 去重后 {len(merged)} 条")
    for event in merged[:8]:
        who = event.entities[0].name if event.entities else ""
        print(f"    {event.event_date or '无日期'} [{event.event_type:<19}] {event.confidence} · {who[:34]} · {event.title[:58]}")

    if args.store and not args.dry:
        from medradar.intelligence.events.store import EventStore

        with EventStore(args.store) as store:
            buckets: dict[str, dict[str, int]] = {}
            for event in merged:
                source_id = str(event.evidence[0].source_type or "openfda") if event.evidence else "openfda"
                counts = store.upsert(event, source_id=source_id)
                bucket = buckets.setdefault(source_id, {"inserted": 0, "updated": 0})
                bucket[counts] += 1
            print(f"  事件库 {args.store}:")
            for source_id, counts in sorted(buckets.items()):
                print(f"    {source_id:<22} 新增 {counts['inserted']} · 更新 {counts['updated']}")
            live = store.latency_hours(phase="live")
            if live:
                print(f"    live 延迟中位 {live[len(live)//2]:.1f} 小时 · 样本 {len(live)}")
            else:
                print("    说明：本轮没有 live 样本（源的数据前沿落后于系统时钟）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
