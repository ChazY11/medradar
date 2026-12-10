"""情报流水线积压探针：有多少观测卡在 AI 队列里，以及按当前速率要多久排完。

为什么需要它（ENG-253 实测）
--------------------------
251 轮把 MAUDE 的 2026 年数据抓进来了（2,055 条），但产品的「现场失效」读的是 `intel_event`，
而事件表里 maude 仍然只有 83 条、最新 2026-10-11。原因不在抓取，在**队列**：

```
maude observation:  AI_PENDING 26,921 · PUBLISHED 6,722
全局 observation:   AI_PENDING 65,682 · PUBLISHED 16,709
```

也就是说：**抓到了 ≠ 进事件表**。发现延迟的真正分母是这条队列，而不是 HTTP 抓取。
`advance` 每轮有 `--limit`（默认 400），一次跑十几分钟——所以积压不是「慢慢会好」，是**结构性欠账**。

用法：
    python tools/probes/probe-backlog-eta.py --db /srv/medradar/data/radar/radar.db
    python tools/probes/probe-backlog-eta.py --db … --rate 20        # 每分钟推进 20 条时算 ETA
"""

from __future__ import annotations

import argparse
import sqlite3
import sys


def all_states(db: str) -> dict[str, int]:
    """`observation.processing_state` 的**全量分布**（含 AI_DONE）。

    ENG-254 校准：`PUBLISHED` 是一个**瞬时状态**——`engine.py` 先发布（事件在此刻写出），
    随后把同一行改成 `AI_PENDING` 去排队富化。所以「PUBLISHED 从 16,209 掉到 400」
    **不是事件丢失**：`intel_event` 一直是 1,935。我上一轮把瞬时状态当成了成果，用错了仪器。
    真正该看的是这一行：`AI_DONE` 为 0 就说明富化**从来没完成过**。
    """
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT processing_state, COUNT(*) FROM observation GROUP BY 1").fetchall()
        events = connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]
    finally:
        connection.close()
    out = {str(state or "?"): int(count or 0) for state, count in rows}
    out["__events__"] = int(events or 0)
    return out


def backlog(db: str) -> tuple[list[tuple[str, int, int]], tuple[int, int]]:
    """返回 (每个源的 (源, 待处理, 已发布), (全局待处理, 全局已发布))。"""
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = connection.execute(
            "SELECT source,"
            "       SUM(CASE WHEN processing_state = 'AI_PENDING' THEN 1 ELSE 0 END),"
            "       SUM(CASE WHEN processing_state = 'PUBLISHED' THEN 1 ELSE 0 END)"
            " FROM observation GROUP BY source"
            " ORDER BY 2 DESC").fetchall()
        totals = connection.execute(
            "SELECT SUM(CASE WHEN processing_state = 'AI_PENDING' THEN 1 ELSE 0 END),"
            "       SUM(CASE WHEN processing_state = 'PUBLISHED' THEN 1 ELSE 0 END)"
            " FROM observation").fetchone()
    finally:
        connection.close()
    per_source = [(str(s or "?"), int(p or 0), int(d or 0)) for s, p, d in rows]
    return per_source, (int(totals[0] or 0), int(totals[1] or 0))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="probe-backlog-eta")
    parser.add_argument("--db", required=True)
    parser.add_argument("--rate", type=float, default=0.0,
                        help="每分钟能推进多少条（实测填进来才算 ETA）")
    parser.add_argument("--top", type=int, default=10)
    args = parser.parse_args(argv)

    states = all_states(args.db)
    events = states.pop("__events__", 0)
    print("  observation 状态全量: " + " · ".join(f"{k} {v:,}" for k, v in
                                                  sorted(states.items(), key=lambda kv: -kv[1])))
    print(f"  intel_event（真事件，页面读它）: {events:,}")
    if states.get("AI_DONE", 0) == 0 and states.get("AI_PENDING", 0):
        print("  ⚠ AI_DONE 为 0：富化**从来没有完成过**，队列只增不减——这是结构性死路，不是积压")
    print()

    per_source, (pending, published) = backlog(args.db)
    print(f"  AI_PENDING 合计 {pending:,} · 当前 PUBLISHED（瞬时态）{published:,}")
    print(f"  {'源':26s} {'待处理':>8s} {'已发布':>8s}")
    for source, waiting, done in per_source[:args.top]:
        print(f"  {source:26s} {waiting:>8,} {done:>8,}")
    if args.rate > 0 and pending:
        minutes = pending / args.rate
        print()
        print(f"  按每分钟 {args.rate:g} 条：还需 {minutes:,.0f} 分钟 ≈ {minutes / 60:,.1f} 小时 "
              f"≈ {minutes / 1440:,.1f} 天")
        print("  提示：ETA 只在速率实测过之后才有意义，别填猜的数。")
    else:
        print()
        print("  没有 --rate 就不给 ETA：**猜出来的天数比没有更糟**。先测一次 advance 的吞吐再填。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
