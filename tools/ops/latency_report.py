#!/usr/bin/env python3
"""目标函数报告：从公开披露到我们发现的延迟。

为什么单独一个命令（round 126）
------------------------------
延迟是这家公司的目标函数，而它此前只以"库里有 N 条"的形式出现。更糟的是相位判据写错了：`discovery_phase` 存的是
"发布至今多久"，于是当初 42.8 小时发现的实时事件，过两天再查就变成 `backfill`——**我们最关心的那个数会随时间自己消失**。

本报告把三件事分开，因为把它们混在一起算中位数等于自我欺骗：

1. **扫描节奏**（我们的手速）：账本里每源相邻两次成功运行的间隔中位数。延迟不可能低于它。
2. **源自身的滞后**（不是我们的问题）：监管记录常常在事件发生后数周才公布。对这些源，"慢"是结构性的。
3. **实测延迟**：`first_detected_at - source_published_at`，按源与相位分开，`live` 用导出判据（≤48 小时）。

用法：
    python tools/ops/latency_report.py                       # 人读
    python tools/ops/latency_report.py --json                # 机器读
    python tools/ops/latency_report.py --fix-phases --db …   # 顺手把 discovery_phase 列按时间戳重算
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events.window import LIVE_WINDOW_HOURS, phase_for_event  # noqa: E402

#: 这些源的披露时间由监管流程决定，不是我们发现得慢。标注出来，避免把结构性滞后算成雷达的问题。
STRUCTURALLY_LATE = {
    "openfda_510k": "510(k) 决定日期由 FDA 公布节奏决定（实测前沿落后约 16 天）",
    "openfda_maude": "MAUDE 记录在事件后录入（实测前沿落后约 61 天）",
    "openfda_recall": "召回记录在行动后公布",
}


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    index = min(len(values) - 1, max(0, int(round((len(values) - 1) * q))))
    return values[index]


def _monitoring_since(path: Path) -> datetime | None:
    """账本里最早一次成功运行 = 我们真正开始盯的时刻。

    有了它，"延迟"才有分母：监控开始**之前**发布的披露，无论我们多快入库，都是回填——把它算进雷达速度是错的题。
    """
    if not path.exists():
        return None
    earliest: datetime | None = None
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not row.get("ok"):
            continue
        try:
            at = datetime.fromisoformat(str(row.get("at")).replace("Z", "+00:00"))
        except (ValueError, TypeError):
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        if earliest is None or at < earliest:
            earliest = at
    return earliest


def _ledger_cadence(path: Path) -> dict[str, float]:
    """每源相邻两次**成功**运行的中位间隔（小时）。这是延迟的下限。"""
    if not path.exists():
        return {}
    stamps: dict[str, list[datetime]] = {}
    for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if not row.get("ok"):
            continue
        try:
            at = datetime.fromisoformat(str(row.get("at")).replace("Z", "+00:00"))
        except (ValueError, TypeError):
            continue
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        stamps.setdefault(str(row.get("source") or "?"), []).append(at)
    out: dict[str, float] = {}
    for source, series in stamps.items():
        series.sort()
        gaps = [(b - a).total_seconds() / 3600.0 for a, b in zip(series, series[1:])]
        if gaps:
            gaps.sort()
            out[source] = round(gaps[len(gaps) // 2], 2)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="latency_report")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--ledger", default="/srv/medradar/data/radar/events_scan.jsonl")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--fix-phases", action="store_true",
                        help="把 discovery_phase 列按时间戳重算（列只给页面读，判据始终导出）")
    parser.add_argument("--record", action="store_true",
                        help="把这轮的读数追加一行进账本，供看趋势。必须带样本数："
                             "不带样本量的中位数读起来就是「我们很实时」，而事实上可能九成算不出来")
    args = parser.parse_args(argv)

    try:
        conn = sqlite3.connect(f"file:{args.db}?mode=ro", uri=True, timeout=60)
    except sqlite3.Error as error:
        print(f"  说不了：打不开事件库（{type(error).__name__}: {error}）")
        return 3

    rows = conn.execute(
        "SELECT source_id, source_published_at, first_detected_at FROM intel_event"
        " WHERE source_published_at IS NOT NULL AND first_detected_at IS NOT NULL").fetchall()
    total = conn.execute("SELECT COUNT(*) FROM intel_event").fetchone()[0]
    conn.close()

    monitoring_since = _monitoring_since(Path(args.ledger))
    per: dict[str, dict] = {}
    all_hours: list[float] = []
    all_live = 0
    eligible_hours: list[float] = []
    eligible_rows: list[tuple[str, float]] = []
    for source, published_raw, detected_raw in rows:
        try:
            published = datetime.fromisoformat(str(published_raw).replace("Z", "+00:00"))
            detected = datetime.fromisoformat(str(detected_raw).replace("Z", "+00:00"))
        except ValueError:
            continue
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        if detected.tzinfo is None:
            detected = detected.replace(tzinfo=timezone.utc)
        hours = (detected - published).total_seconds() / 3600.0
        if hours < 0:
            continue
        bucket = per.setdefault(str(source), {"hours": [], "live": 0, "backfill": 0})
        bucket["hours"].append(hours)
        phase = phase_for_event(source, hours)
        bucket[phase] += 1
        all_live += int(phase == "live")
        all_hours.append(hours)
        # 监控开始之后才发布的披露，才是"我们多快"的分母；之前的都是回填。
        if monitoring_since is not None and published >= monitoring_since:
            eligible_hours.append(hours)
            eligible_rows.append((str(source), hours))

    cadence = _ledger_cadence(Path(args.ledger))
    for source, bucket in per.items():
        bucket["hours"].sort()
        bucket["n"] = len(bucket["hours"])
        bucket["median_hours"] = round(_percentile(bucket["hours"], 0.5), 2)
        bucket["p90_hours"] = round(_percentile(bucket["hours"], 0.9), 2)
        bucket["min_hours"] = round(bucket["hours"][0], 2)
        bucket["cadence_hours"] = cadence.get(source)
        bucket["structurally_late"] = source in STRUCTURALLY_LATE
        del bucket["hours"]

    all_hours.sort()
    eligible_hours.sort()
    summary = {
        "monitoring_since": monitoring_since.isoformat(timespec="seconds") if monitoring_since else None,
        "eligible_events": len(eligible_hours),
        "eligible_live": sum(1 for source, hours in eligible_rows if phase_for_event(source, hours) == "live"),
        "eligible_median_hours": round(_percentile(eligible_hours, 0.5), 2) if eligible_hours else None,
        "events_total": total,
        "with_timestamps": len(all_hours),
        "live_window_hours": LIVE_WINDOW_HOURS,
        "live": all_live,
        "backfill": len(all_hours) - all_live,
        "median_hours": round(_percentile(all_hours, 0.5), 2) if all_hours else None,
        "sources": per,
    }

    if args.fix_phases:
        from medradar.intelligence.events.store import EventStore
        with EventStore(args.db) as store:
            touched = store.recompute_phases()
        summary["phases_recomputed"] = touched

    if args.record:
        # 只记两个数：可测的样本与算不了的比例。目标函数是延迟，但**不可测的比例同样是指标**。
        unmeasurable = summary["events_total"] - summary["with_timestamps"]
        row = {
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "source": "latency",
            "ok": True,
            "found": summary["eligible_events"],
            "stored": 0,
            "updated": 0,
            "note": (f"监控起点后 {summary['eligible_events']} 条 · 中位 {summary['eligible_median_hours']}h"
                     f" · 算不了 {unmeasurable}/{summary['events_total']}"),
        }
        try:
            with open(args.ledger, "a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError as error:
            print(f"    账本写不进去（{type(error).__name__}）——本轮读数仍然有效，只是没留痕")

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    since = summary["monitoring_since"] or "（账本里没有成功记录）"
    print(f"  ===== 雷达速度（只算监控开始之后发布的披露）=====")
    print(f"    监控起点 {since} · 此后发布并已发现的披露 {summary['eligible_events']} 条"
          f" · 其中 ≤{LIVE_WINDOW_HOURS}h 发现 {summary['eligible_live']} 条"
          f" · 中位 {summary['eligible_median_hours']} 小时")
    if summary["eligible_events"] == 0:
        print("    说不了：监控开始之后还没有已发现的新披露——这个数字只能随时间积累，不能回填造出来")
    print()
    print(f"  ===== 回填历史（不代表速度，只说明我们补了哪些课）=====")
    print(f"    事件库 {total} 行 · 带完整时间 {len(all_hours)} 条 · live 判据 ≤{LIVE_WINDOW_HOURS}h")
    print(f"    live {summary['live']} · backfill {summary['backfill']} · 中位 {summary['median_hours']} 小时")
    if summary.get("phases_recomputed"):
        print(f"    discovery_phase 列已按时间戳重算 {summary['phases_recomputed']} 行")
    print()
    print(f"    {'来源':<20} {'n':>4} {'live':>5} {'中位h':>8} {'p90h':>9} {'最快h':>8} {'扫描节奏h':>10}")
    for source, bucket in sorted(per.items(), key=lambda kv: -(kv[1]["p90_hours"] or 0)):
        cad = "—" if bucket["cadence_hours"] is None else f"{bucket['cadence_hours']:.1f}"
        print(f"    {source:<20} {bucket['n']:>4} {bucket['live']:>5} {bucket['median_hours']:>8}"
              f" {bucket['p90_hours']:>9} {bucket['min_hours']:>8} {cad:>10}")
    late = [s for s in per if s in STRUCTURALLY_LATE]
    if late:
        print()
        print("  结构性滞后（不是我们发现得慢，是源本身事后才公布）：")
        for source in late:
            print(f"    {source}: {STRUCTURALLY_LATE[source]}")
    if summary["live"] == 0:
        print()
        print("  说不了：目前没有 live 样本——上面的中位数全部是回填，不代表雷达的实时能力")
    return 0


if __name__ == "__main__":
    sys.exit(main())
