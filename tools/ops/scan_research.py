#!/usr/bin/env python3
"""D 网络扫描：把观测表里的科研记录变成事件。

    python tools/ops/scan_research.py --store /srv/medradar/data/radar/radar.db
    python tools/ops/scan_research.py --dry --limit 20          # 只看抽出来的事件

只读观测表、只写事件库；幂等（同一项目重复运行只会更新）。省略 --limit 扫描全部观测；
显式 --limit 保留为有界抽样，不能用于声称完整覆盖。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events.research import SOURCE_ID, collect  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_research")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--limit", type=int, default=None,
                        help="optional bounded sample over observations; omit to scan every observation")
    parser.add_argument("--store", default="", help="事件库路径（写入）")
    parser.add_argument("--dry", action="store_true", help="只看结果，不写库")
    args = parser.parse_args(argv)

    events, failures = collect(args.db, limit=args.limit)
    merged = link_deal_states(dedupe(events))
    print(f"  来源 {SOURCE_ID} · 抽出 {len(events)} 条 → 去重 {len(merged)} 条")
    for reason, detail in failures.items():
        print(f"    ! {reason}: {detail}")

    for event in sorted(merged, key=lambda e: (e.event_date or "9999", -e.importance))[:12]:
        who = "、".join(f"{e.name}({e.role})" for e in event.entities)
        amount = event.extra.get("award_amount_usd")
        money = f"${amount:,.0f}" if isinstance(amount, (int, float)) else "金额未公布"
        print(f"    {event.event_date or '无日期':<11} {money:<14} {event.extra.get('project_num','')[:18]:<20} {event.title[:62]}")
        print(f"        {who[:110]}")

    if args.dry or not merged:
        return 0
    if not args.store:
        print("  说明：没有给 --store，事件没有入库")
        return 0

    from medradar.intelligence.events.store import EventStore

    with EventStore(args.store) as store:
        counts = store.upsert_many(merged, source_id=SOURCE_ID)
        by_type = store.counts_by_type()
        live = store.latency_hours(phase="live")
    print(f"  事件库 {args.store}: 新增 {counts['inserted']} · 更新 {counts['updated']}")
    print(f"    库内按类型: {by_type}")
    if live:
        middle = live[len(live) // 2]
        print(f"    实时发现：中位 {middle:.1f} 小时 · 样本 {len(live)}")
    else:
        print("    说明：这个来源目前没有 live 样本（NIH 记录本身按财年批量公布，属于结构性滞后）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
