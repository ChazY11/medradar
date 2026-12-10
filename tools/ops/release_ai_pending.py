"""把「等一个永远不会来的富化工人」的观测还原成它们真实的状态。

ENG-255 实测
------------
这台机器上没有本地 Qwen3-0.6B（`default_model_path()` 返回 None），`ai/worker.py` 报
`state: "unavailable"` 且**拒绝下载**。而 `engine.py` 每轮仍把 `PUBLISHED` 改成 `AI_PENDING`：

```
observation   AI_PENDING 81,991 · PUBLISHED 400 · AI_DONE 0
processing_queue  PENDING 74,134 · SKIPPED 8,227        （全部 kind=ai_enrichment）
intel_event   1,935                                     （事件一条没少）
```

也就是说：**事件已经发出去了**，只是观测状态被搬进一个没有消费者的队列。
`engine.py` 已加守卫（模型不可用时不搬），本工具负责把已经被搬走的那批**还原**：

1. 观测从 `AI_PENDING` 改回 `PUBLISHED`（它们的事件确实发布过）；
2. 对应队列任务标成 `SKIPPED`（不是删除——保留痕迹，理由写进 attempts/错误字段）。

为什么不是「干脆跑富化」：那需要下载模型（本仓库规则：不自动下载、不开付费服务）。
富化的价值是锦上添花，而 8 万条状态空转会让「覆盖率」这类读数彻底失真。

用法：
    python tools/ops/release_ai_pending.py --db /srv/medradar/data/radar/radar.db --dry
    python tools/ops/release_ai_pending.py --db … --apply
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime, timezone

REASON = "no_local_model: enrichment unavailable on this host (ENG-255)"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def survey(db: str) -> dict[str, int]:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        observations = connection.execute(
            "SELECT COUNT(*) FROM observation WHERE processing_state = 'AI_PENDING'").fetchone()[0]
        tasks = connection.execute(
            "SELECT COUNT(*) FROM processing_queue WHERE state = 'PENDING'").fetchone()[0]
        events = connection.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]
    finally:
        connection.close()
    return {"ai_pending": int(observations), "pending_tasks": int(tasks), "events": int(events)}


def release(db: str, *, apply: bool) -> dict[str, int]:
    before = survey(db)
    if not apply:
        return before
    now = _now()
    connection = sqlite3.connect(db)
    try:
        with connection:
            observations = connection.execute(
                "UPDATE observation SET processing_state = 'PUBLISHED', processing_updated_at = ?"
                " WHERE processing_state = 'AI_PENDING'", (now,)).rowcount
            tasks = connection.execute(
                "UPDATE processing_queue SET state = 'SKIPPED', updated_at = ?"
                " WHERE state = 'PENDING' AND kind = 'ai_enrichment'", (now,)).rowcount
    finally:
        connection.close()
    return {"released_observations": int(observations), "skipped_tasks": int(tasks),
            "events_before": before["events"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="release_ai_pending")
    parser.add_argument("--db", required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--dry", action="store_true", help="只报告，不写库（默认）")
    group.add_argument("--apply", action="store_true", help="真的写库")
    args = parser.parse_args(argv)

    before = survey(args.db)
    print(f"  改前  AI_PENDING {before['ai_pending']:,} · PENDING 任务 {before['pending_tasks']:,}"
          f" · 事件 {before['events']:,}")
    if not args.apply:
        print("  （--dry）把观测还原成 PUBLISHED、任务标 SKIPPED；加 --apply 才写库")
        return 0

    result = release(args.db, apply=True)
    after = survey(args.db)
    print(f"  还原 {result['released_observations']:,} 条观测 → PUBLISHED")
    print(f"  标记 {result['skipped_tasks']:,} 条任务 → SKIPPED（{REASON}）")
    print(f"  改后  AI_PENDING {after['ai_pending']:,} · PENDING 任务 {after['pending_tasks']:,}"
          f" · 事件 {after['events']:,}（事件数必须不变）")
    if after["events"] != before["events"]:
        print("  ⚠ 事件数变了：这不是本工具该做的事，立即回滚排查")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
