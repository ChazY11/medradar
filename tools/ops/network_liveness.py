#!/usr/bin/env python3
"""为什么某条网络的 live 样本是 0：是源自己滞后，还是我们没在扫。

背景（第 305 轮实测，2026-12-12）
--------------------------------
`discovery_latency` 的「网络 × 相位」表显示：

    C 监管      live n=2      backfill n=819
    D 科研与临床 live n=0      backfill n=172
    E 知识产权  live n=0      backfill n=401

看第一行容易得出「C 网络没在做增量」。实际上上游自己就滞后：

    openFDA 510(k) 上游最新 decision_date = 2026-11-29，而当天是 2026-12-12
    → 任何来自这个接口的事件，被我们看到时都已经 ≥ 13 天旧
    → `discovery_phase` 的定义是「披露后 48 小时内看见」，所以**这批源永远不可能是 live**

这不是缺陷，是一条**能力边界**：想拿到 C 网络的 live，必须换一种"在批准当天就说话"的源
（FDA 新闻稿 RSS、每周 510(k) 清单页），而不是更频繁地轮询批量接口。

这个工具把这件事变成可核对的数：
* 每个源自身的滞后下限 = 它的 backfill 事件里 `first_detected_at - published` 的中位数；
  这个数就是"即使我们现在就抓到，最快也要晚这么久"；
* 若某条网络的 live 为 0，而那些源的滞后下限都 > 48 小时 → 结论是「源的问题」；
* 若有源的滞后下限 < 48 小时而 live 仍为 0 → 结论是「我们的扫描没排到它」。
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"
LIVE_WINDOW_HOURS = 48.0


def _hours(published: str | None, detected: str | None) -> float | None:
    if not published or not detected:
        return None
    try:
        start = datetime.fromisoformat(str(published).replace("Z", "+00:00"))
        end = datetime.fromisoformat(str(detected).replace("Z", "+00:00"))
    except ValueError:
        return None
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    if end.tzinfo is None:
        end = end.replace(tzinfo=timezone.utc)
    return (end - start).total_seconds() / 3600.0


def _median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def analyse(db_path: str) -> list[dict]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute(
            "SELECT source_id, source_published_at, event_date, first_detected_at, discovery_phase "
            "FROM intel_event").fetchall()
    finally:
        conn.close()

    per_source: dict[str, dict] = {}
    for source_id, published, event_date, detected, phase in rows:
        bucket = per_source.setdefault(str(source_id), {"live": 0, "backfill": 0, "floors": []})
        bucket[str(phase or "?")] = bucket.get(str(phase or "?"), 0) + 1
        hours = _hours(published or event_date, detected)
        if hours is not None and phase == "backfill":
            bucket["floors"].append(hours)

    out: list[dict] = []
    for source, bucket in sorted(per_source.items()):
        floor = _median(bucket["floors"])
        out.append({"source": source, "live": bucket.get("live", 0),
                    "backfill": bucket.get("backfill", 0),
                    "self_lag_hours": round(floor, 1) if floor is not None else None})
    return out


def verdict(row: dict) -> str:
    """一句话说清这条源为什么出不了 live。"""
    floor = row.get("self_lag_hours")
    if row.get("live", 0) > 0:
        return "有 live 样本"
    if floor is None:
        return "没有可测样本"
    if floor > LIVE_WINDOW_HOURS:
        return f"源自身滞后 {floor:.0f}h > {LIVE_WINDOW_HOURS:.0f}h ⇒ live 不可能"
    return f"源滞后只有 {floor:.0f}h，却是 0 条 live ⇒ 我们的扫描没排到它"


# 直接当脚本跑时（`python tools/ops/network_liveness.py`），Python 把**脚本所在目录**
# 放进 sys.path[0]，而不是仓库根——所以 `tools.ops.*` 在这里 import 不到（实测：
# ModuleNotFoundError: No module named 'tools'）。与 `feeds.py` 里记过的是同一个坑。
try:  # `python -m tools.ops.network_liveness`
    from tools.ops.network_liveness_steady import steady_state  # noqa: E402
except ImportError:  # `python tools/ops/network_liveness.py`
    from network_liveness_steady import steady_state  # type: ignore  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--markdown", metavar="PATH", default="")
    args = parser.parse_args(argv)

    rows = analyse(args.db)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0

    steady_by_source = {row["source"]: row for row in steady_state(args.db)}
    print("  源                         live  backfill  自身滞后h  稳态延迟h  结论")
    for row in rows:
        floor = "—" if row["self_lag_hours"] is None else f"{row['self_lag_hours']:.0f}"
        steady = steady_by_source.get(row["source"], {}).get("steady_lag_hours")
        steady_text = "—" if steady is None else f"{steady:.2f}"
        print(f"  {row['source']:<24}{row['live']:>6}{row['backfill']:>10}{floor:>11}{steady_text:>13}  {verdict(row)}")

    if args.markdown:
        target = Path(args.markdown)
        lines = ["# 各源的 live 能力边界（生成物，勿手改）", "",
                 "| 源 | live | backfill | 自身滞后(小时) | 结论 |", "|---|---:|---:|---:|---|"]
        for row in rows:
            floor = "—" if row["self_lag_hours"] is None else f"{row['self_lag_hours']:.0f}"
            lines.append(f"| `{row['source']}` | {row['live']} | {row['backfill']} | {floor} | {verdict(row)} |")
        lines += ["", "生成命令：`python tools/ops/network_liveness.py --markdown docs/radar/NETWORK_LIVENESS.md`", ""]
        target.write_text("\n".join(lines), encoding="utf-8")
        print(f"  已写 {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
