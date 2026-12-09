"""每个源真实的产出率 —— 用事件库算，不用账本的 `found`。

为什么不能用账本
----------------
第 197 轮实测：`events_scan.jsonl` 里 8 个源的 `found` 永远是 0（news / nih_grants / procurement /
patents / mhra / cninfo / rss_media / company_index），而数据库里它们在写事件（cninfo 62 条、
patents 401 条、procurement 300 条…）。

原因：`found` 只由扫描链壳脚本对**部分**车道采集；`ledger.note_source_success()` 的签名里根本没有
`found` 参数（`def note_source_success(self, source_id, *, run_id, observed_update=False)`）。
所以按账本判"哪个源不值得每轮跑"，会得出 8 个源全是零产出的错结论——**一个数在对错的题目上**。

这个工具改从事件库算：每个源有多少事件、最近 7/30 天的产出、以及"距上次有新增多少天"。
降频会提高发现延迟，所以节奏必须由产出率决定，不能一刀切。

用法：
    python tools/ops/source_yield.py --db /srv/medradar/data/radar/radar.db
    python tools/ops/source_yield.py --db … --json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date, datetime, timedelta, timezone


def collect(db: str, *, days_recent: int = 7) -> list[dict]:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    connection.row_factory = sqlite3.Row
    rows = connection.execute(
        """
        SELECT source_id,
               COUNT(*)                                   AS events,
               MIN(COALESCE(source_published_at, event_date)) AS first_published,
               MAX(COALESCE(source_published_at, event_date)) AS last_published,
               MAX(COALESCE(discovery_phase, ''))         AS phase
        FROM intel_event
        GROUP BY source_id
        """
    ).fetchall()

    today = datetime.now(timezone.utc).date()
    recent_cut = (today - timedelta(days=days_recent)).isoformat()

    out: list[dict] = []
    for row in rows:
        recent = connection.execute(
            """SELECT COUNT(*) FROM intel_event
               WHERE source_id = ? AND COALESCE(source_published_at, event_date) >= ?""",
            (row["source_id"], recent_cut),
        ).fetchone()[0]
        last = (row["last_published"] or "")[:10]
        days_since = None
        if last:
            try:
                days_since = (today - date.fromisoformat(last)).days
            except ValueError:
                days_since = None
        out.append({
            "source_id": row["source_id"],
            "events": row["events"],
            f"last_{days_recent}d": recent,
            "last_published": last,
            "days_since_last": days_since,
        })
    connection.close()
    return sorted(out, key=lambda item: (-(item[f"last_{days_recent}d"]), -item["events"]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="source_yield")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    rows = collect(args.db, days_recent=args.days)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    total = sum(item["events"] for item in rows)
    print(f"  事件库 {total} 条 · {len(rows)} 个源 · 判断依据是**库里的产出**，不是账本的 found")
    print("  %-26s %7s %10s %12s %8s" % ("源", "总事件", f"近{args.days}天", "最近发布日", "距今天"))
    for item in rows:
        print("  %-26s %7d %10d %12s %8s" % (
            item["source_id"], item["events"], item[f"last_{args.days}d"],
            item["last_published"] or "—",
            "—" if item["days_since_last"] is None else item["days_since_last"]))
    # 日期形状不一致检查：库里混着 `20261006` 与 `2026-10-06` 时，任何按日期排序/算天数的地方
    # 都会静默出错（第 197 轮把 maude 算成"64 天前"就是这么来的）。**让工具自己报警。**
    odd = []
    connection = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True)
    for source_id, value in connection.execute(
            "SELECT DISTINCT source_id, source_published_at FROM intel_event "
            "WHERE source_published_at IS NOT NULL AND source_published_at != ''"):
        text = str(value)
        if len(text) >= 10 and text[4:5] == "-":
            continue
        if text.isdigit() and len(text) == 8:
            odd.append((source_id, text))
    connection.close()
    if odd:
        print(f"  ! 日期形状不是 ISO 的源：{len(odd)} 处，例如 {odd[:3]}")
    else:
        print("  日期形状检查：全部为 ISO（YYYY-MM-DD…）")

    idle = [item for item in rows if item[f"last_{args.days}d"] == 0]
    print(f"  近 {args.days} 天零新增的源：{len(idle)} 个"
          + (f"（{', '.join(i['source_id'] for i in idle)}）" if idle else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
