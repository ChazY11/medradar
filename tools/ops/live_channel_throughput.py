#!/usr/bin/env python3
"""How fast does the live channel actually produce events - and when will a rate be measurable?

R109 established that the real detection lag can only be measured on `live` events. This measures what the live channel
produces today and turns 「wait for more data」 into an arithmetic statement with a date.

三件事，都是数：

1. **产出速率**：`discovery_phase='live'` 的事件按日计数，给最近若干天的中位数（不用均值，也不做趋势外推）；
2. **目标量**：要给出中位数与区间，样本至少 30 条同类事件——按当前速率算还需要多少天；
3. **瓶颈**：`source_state` 的节奏 vs `sync_run` 的实际运行间隔——配置说 2 小时，实际是不是 2 小时。

用法：
    python tools/ops/live_channel_throughput.py
    python tools/ops/live_channel_throughput.py --type regulatory_approval --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
import sys
from datetime import date, datetime, timedelta

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
TARGET = 30


def daily_counts(radar: str, event_type: str | None = None) -> dict[str, int]:
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    try:
        query = ("SELECT substr(first_detected_at,1,10) AS day, count(*) FROM intel_event"
                 " WHERE discovery_phase = 'live'")
        params: tuple = ()
        if event_type:
            query += " AND event_type = ?"
            params = (event_type,)
        query += " GROUP BY 1 ORDER BY 1"
        return {str(day): int(count) for day, count in connection.execute(query, params)}
    finally:
        connection.close()


def summarise(counts: dict[str, int], *, target: int = TARGET) -> dict:
    """Rate from the observed days **up to the newest**, not from a calendar assumption."""
    if not counts:
        return {"days_observed": 0, "events": 0, "per_day": 0.0, "eta_days": None}
    days = sorted(counts)
    events = sum(counts.values())
    span = (date.fromisoformat(days[-1]) - date.fromisoformat(days[0])).days + 1
    per_day = events / span if span else 0.0
    remaining = max(0, target - events)
    eta = (remaining / per_day) if per_day > 0 else None
    return {"days_observed": span, "events": events, "per_day": round(per_day, 2),
            "median_per_day": statistics.median(counts.values()),
            "eta_days": (round(eta, 1) if eta is not None else None),
            "target": target, "remaining": remaining}


def run_intervals(radar: str, source: str) -> dict:
    """Configured cadence against the actual gap between consecutive successful runs."""
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        stamps = [row[0] for row in connection.execute(
            "SELECT started_at FROM sync_run WHERE source = ? AND status = 'OK'"
            " ORDER BY started_at DESC LIMIT 20", (source,))]
        cadence = connection.execute(
            "SELECT cadence_hours FROM source_state WHERE source_id = ?", (source,)).fetchone()
    finally:
        connection.close()
    parsed = []
    for stamp in stamps:
        try:
            parsed.append(datetime.fromisoformat(str(stamp)[:19]))
        except ValueError:
            continue
    gaps = [(parsed[index] - parsed[index + 1]).total_seconds() / 3600 for index in range(len(parsed) - 1)]
    return {"source": source,
            "configured_hours": cadence[0] if cadence else None,
            "runs_seen": len(parsed),
            "median_gap_hours": (round(statistics.median(gaps), 2) if gaps else None)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--type", default=None, help="限定事件类型，例如 regulatory_approval")
    parser.add_argument("--source", action="append", default=None,
                        help="检查这些来源的运行间隔（可多次给）；省略则不查")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    counts = daily_counts(args.radar, args.type)
    summary = summarise(counts)
    intervals = [run_intervals(args.radar, source) for source in (args.source or [])]
    data = {"event_type": args.type or "all", "daily": counts, "summary": summary,
            "intervals": intervals}
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    label = args.type or "全部 live 事件"
    print(f"live 通道产能 · {label} · 观测 {summary['days_observed']} 天 · {summary['events']} 条")
    for day, count in sorted(counts.items()):
        print(f"    {day}  {'#' * min(count, 40)} {count}")
    print(f"  速率 {summary['per_day']}/天（中位 {summary.get('median_per_day')}/天）")
    if summary["events"] >= TARGET:
        print(f"  已达 {TARGET} 条：可以给中位数与区间了。")
    elif summary["eta_days"] is None:
        print(f"  近期没有任何产出：给不出达到 {TARGET} 条的日期，只能说「当前速率为 0」。")
    else:
        eta = date.fromisoformat(max(counts)) + timedelta(days=summary["eta_days"])
        print(f"  距 {TARGET} 条还差 {summary['remaining']} 条 · 按当前速率约 {summary['eta_days']} 天（约 {eta}）")
        print("  **这是按当前速率的外推，不是承诺**：速率变了日期就变。")
    for slot in intervals:
        print(f"  {slot['source']}: 配置 {slot['configured_hours']}h · "
              f"实测中位间隔 {slot['median_gap_hours']}h（近 {slot['runs_seen']} 次运行）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
