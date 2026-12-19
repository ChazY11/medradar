#!/usr/bin/env python3
"""港交所披露易 → 事件库。

用法：
    python tools/ops/scan_hkex.py --dry --days 30
    python tools/ops/scan_hkex.py --store /srv/medradar/data/radar/radar.db --days 30

会打印名单的**解析率**（哪几家能取到公告、哪几家连代码都解析不出来）——名单本身也要被验证，不能假定有效。

2026-12-19：与 `scan_cninfo.py` / `scan_cn_media.py` 同一条规矩——**读不到 ≠ 看过了，没有**。
旧路径对全名单失败照样 `return 0`，而且从不写台账：披露易被限流、整站 5xx 或本机出口不通的那一天，
`events_scan.jsonl` 记成 `ok=true found=0`，`source_state` 里连 `hkex_news` 这一行都没有。
现在：
  * 全部公司都失败 → 非零退出 + `note_source_failure`，不写事件、不写 `last_success_check_at`；
  * 部分失败 → 读到的那部分照常入库，失败留痕，不宣称整体成功（`note_source_observed`）；
  * 全部成功 → `note_source_success`。
"""
from __future__ import annotations

import argparse
import sys
from datetime import date, datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events import hkex  # noqa: E402
from medradar.intelligence.events.schema import dedupe, link_deal_states  # noqa: E402

SOURCE_ID = "hkex_news"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="scan_hkex")
    parser.add_argument("--store", default="", help="写入 radar.db（幂等）")
    parser.add_argument("--days", type=int, default=30, help="回看天数")
    parser.add_argument("--dry", action="store_true", help="只打印")
    args = parser.parse_args(argv)

    end = date.today()
    start = end - timedelta(days=args.days)
    targets = hkex.TARGETS
    events, failures = hkex.collect(start=start.strftime("%Y%m%d"), end=end.strftime("%Y%m%d"))
    print(f"  区间 {start} ~ {end} · 名单 {len(targets)} 家")
    print(f"  取到事件 {len(events)} 条 · 覆盖 {len(targets) - len(failures)}/{len(targets)} 家")
    for code, why in failures.items():
        print(f"    ! {code} {targets.get(code, '')}：{why}")

    merged = link_deal_states(dedupe(events))
    print(f"  去重后 {len(merged)} 条")
    for event in sorted(merged, key=lambda e: (e.source_published_at or ""), reverse=True)[:12]:
        names = " / ".join(e.name for e in event.entities)
        print(f"    {event.event_date or '无日期'} [{event.event_type:<19}] {event.confidence} · {names[:40]}")
        print(f"        {event.title[:88]}")

    if args.store and not args.dry:
        from medradar.intelligence.events.store import EventStore
        from medradar.radar.ledger import ObservationLedger

        run_id = f"{SOURCE_ID}:{_now()}"
        # 全部公司都失败 ≠ 看过了没有公告。名单里每一家都拿不到响应时，空事件和「今天真的没披露」
        # 长得一模一样；分母（名单家数）与 failures 才能区分，见 DATA_STRATEGY §2c 的静默零条。
        unreadable = bool(failures) and len(failures) >= len(targets)
        with ObservationLedger(args.store) as ledger:
            # ensure_source 必须在 note_source_failure 之前：后者只 UPDATE source_state，
            # 没有这一行时连续失败计数会加在一个不存在的源上。
            ledger.ensure_source(SOURCE_ID, label="港交所披露易 公告（A 网络·香港）",
                                 adapter_version="events/hkex.py@118",
                                 cadence_hours=2, access_state="ENABLED",
                                 access_reason="HKEX titleSearchServlet public JSON, no key required")
            if failures:
                first = next(iter(failures.items()))
                ledger.note_source_failure(
                    SOURCE_ID, run_id=run_id,
                    message=(f"{len(failures)}/{len(targets)} 家公司失败；首个 {first[0]} "
                             f"{targets.get(first[0], '')}: {first[1]}")[:500])
            if unreadable:
                print(f"  台账: {len(failures)}/{len(targets)} 家公司全部失败 —— 记一次失败，不记成功")
                return 1  # 非零退出：链上的 step 才会把它记成 ok=false / FAILED+1
            with EventStore(args.store) as store:
                counts = store.upsert_many(merged, source_id=SOURCE_ID)
                print(f"  事件库 {args.store}: 新增 {counts['inserted']} · 更新 {counts['updated']}")
                by_type = store.counts_by_type()
                print(f"    库内按类型: {by_type}")
            if failures:
                # 部分失败：读到的那部分照常入库，但不宣称整体成功（不能把 consecutive_failures 清零）。
                ledger.note_source_observed(SOURCE_ID, run_id=run_id)
                print(f"  台账: 已登记 {SOURCE_ID}，{len(failures)}/{len(targets)} 家公司失败、其余仍有产出")
            else:
                ledger.note_source_success(SOURCE_ID, run_id=run_id,
                                           observed_update=bool(counts["inserted"]))
                print(f"  台账: 已登记 {SOURCE_ID} 并记一次成功")
    return 0


if __name__ == "__main__":
    sys.exit(main())
