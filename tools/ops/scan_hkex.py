#!/usr/bin/env python3
"""港交所披露易 → 事件库。

用法：
    python tools/ops/scan_hkex.py --dry --days 30
    python tools/ops/scan_hkex.py --store /srv/medradar/data/radar/radar.db --days 30

会打印名单的**解析率**（哪几家能取到公告、哪几家连代码都解析不出来）——名单本身也要被验证，不能假定有效。
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import hkex  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_hkex")
    parser.add_argument("--store", default="", help="写入 radar.db（幂等）")
    parser.add_argument("--days", type=int, default=30, help="回看天数")
    parser.add_argument("--dry", action="store_true", help="只打印")
    args = parser.parse_args(argv)

    end = date.today()
    start = end - timedelta(days=args.days)
    events, failures = hkex.collect(start=start.strftime("%Y%m%d"), end=end.strftime("%Y%m%d"))
    print(f"  区间 {start} ~ {end} · 名单 {len(hkex.TARGETS)} 家")
    print(f"  取到事件 {len(events)} 条 · 覆盖 {len(hkex.TARGETS) - len(failures)}/{len(hkex.TARGETS)} 家")
    for code, why in failures.items():
        print(f"    ! {code} {hkex.TARGETS.get(code, '')}：{why}")

    merged = link_deal_states(dedupe(events))
    print(f"  去重后 {len(merged)} 条")
    for event in sorted(merged, key=lambda e: (e.source_published_at or ""), reverse=True)[:12]:
        names = " / ".join(e.name for e in event.entities)
        print(f"    {event.event_date or '无日期'} [{event.event_type:<19}] {event.confidence} · {names[:40]}")
        print(f"        {event.title[:88]}")

    if args.store and not args.dry:
        from medradar.intelligence.events.store import EventStore

        with EventStore(args.store) as store:
            counts = store.upsert_many(merged, source_id="hkex_news")
            print(f"  事件库 {args.store}: 新增 {counts['inserted']} · 更新 {counts['updated']}")
            by_type = store.counts_by_type()
            print(f"    库内按类型: {by_type}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
