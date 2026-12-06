#!/usr/bin/env python3
"""行业媒体 RSS → 线索事件 → 事件库。

用法：
    python tools/ops/scan_news_leads.py --store /srv/medradar/data/radar/radar.db
    python tools/ops/scan_news_leads.py --dry          # 只看抽到哪些线索

线索与事实的区别写在 schema 里：媒体标题的置信度上限 0.5，且 `event_date` 是**报道日**而不是交易发生日。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import news_rss  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_news_leads")
    parser.add_argument("--store", default="", help="写入 radar.db（跨运行幂等）")
    parser.add_argument("--dry", action="store_true", help="只打印，不写库")
    args = parser.parse_args(argv)

    events, failures = news_rss.collect()
    print(f"  取到线索 {len(events)} 条")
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
                counts = store.upsert(event, source_id=source_id)
                bucket = by_source.setdefault(source_id, {"inserted": 0, "updated": 0})
                bucket[counts] += 1
            print(f"  事件库 {args.store}:")
            for source_id, counts in sorted(by_source.items()):
                print(f"    {source_id:<22} 新增 {counts['inserted']} · 更新 {counts['updated']}")
            live = store.latency_hours(phase="live")
            if live:
                print(f"    live 延迟中位 {live[len(live)//2]:.1f} 小时 · 样本 {len(live)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
