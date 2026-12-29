#!/usr/bin/env python3
"""发现时延：从**公开披露**到我们看见，分 live 与 backfill 两条，按来源拆开。

**为什么这个工具必须存在，以及它是第三次修正同一个数。**

R28 收尾时，事件扫描自己打了一行 `live 33 · backfill 1908 · 中位 1614.97 小时`。我第一反应是拿
`intel_event.event_date` 算时延，得到：

    按 event_date 算：中位 17.8h · p90 52.5h · max 35,250h（≈4 年）

那个 35,250h 的来源是三条 usaspending 事件：`event_date` 是**合同起始日**（2022/2023/2024），而它们
**披露**于 2026-12-07/08。用合同起始日算「我们多快看见」，等于问「这份合同的开工日到我们读到公告隔了多久」——
又一个在错题上正确的数。

写库时的相位判定用的是 `source_published_at`（进入公共记录的那一刻），这是对的。所以本工具也用这个时钟：

    按披露时钟算：LIVE 37 条 · 中位 0.8h · p90 31.0h

**同时暴露一个真 bug：4 条负时延**（我们先看见、它后被发布）。全部集中在 `hkex_news` 与
`news_prnews_health`，偏移 7.5–7.9 小时 —— 港交所/PR 稿的发布时间按 UTC+8 记录，却被当成 UTC 解析。
负时延不只是难看的数：它会让事件被判成 live，从而污染「雷达多快」这个指标本身。

只读。用法：

    python tools/ops/discovery_latency.py
    python tools/ops/discovery_latency.py --json
    python tools/ops/discovery_latency.py --phase live --limit 15
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import median

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"


_OFFSETS: dict[str, int] = {}


def _declared_offsets() -> dict[str, int]:
    """源声明的时区偏移（小时）。用来纠正**修复之前**写入的旧行。

    第 303 轮实测：`news_prnews_health` -7.67h、`hkex_news` -7.55h——负时延不是速度，
    是「本地时间被当成 UTC」。解析器已经修好（新行正确），但库里旧的 3 条仍是错值。
    这里按同一张声明表在**读取时**纠正，并单独计数，不篡改数据。
    """
    try:
        from medradar.intelligence.events.news_rss import SOURCE_TZ  # type: ignore
        return dict(SOURCE_TZ)
    except Exception:  # noqa: BLE001 - 读不到就不纠正，而不是猜
        return {}


def _hours(published: str | None, detected: str | None) -> float | None:
    """Hours from disclosure to discovery, on **aware** timestamps.

    Do not slice to 19 characters: an aware value like 2026-12-08T13:14:00+08:00 loses its offset that way and
    reads as UTC, which is exactly the bug this tool was written to expose (R30).
    """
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


def _is_fpds_lower_bound(source_id: object, extra_json: object) -> bool:
    if str(source_id or "") != "usaspending_procurement":
        return False
    try:
        extra = json.loads(str(extra_json or "{}"))
    except (TypeError, ValueError):
        return False
    return (isinstance(extra, dict)
            and extra.get("latency_basis") == "lower_bound_from_fpds_last_modified")


def _percentile(values: list[float], share: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(len(ordered) * share) - 1))
    return ordered[index]


def _networks_of(source_id: str) -> tuple[str, ...]:
    """一个源属于哪几条情报网络（A–F）。读不到就说「未标注」，不猜。"""
    try:
        from medradar.radar.source_health import networks_of  # type: ignore
        found = tuple(networks_of(source_id) or ())
    except Exception:  # noqa: BLE001
        found = ()
    return found or ("未标注",)


def by_network(samples: list[dict]) -> list[dict]:
    """按「网络 × 相位」交叉。**这是目标函数唯一该看的表**：

    整个项目的判据是「从公开披露到我们发现的延迟」，而它只在 `live` 相位上成立——
    `backfill` 是我们事后回填历史，量出来的是**数据源自己的滞后**，不是雷达的速度。
    把两者混在一张表里，会让 831 小时看起来像「我们反应慢」，其实是 openFDA 每周才更新。
    """
    buckets: dict[tuple[str, str], list[float]] = {}
    for item in samples:
        phase = str(item.get("phase") or "?")
        for net in _networks_of(str(item.get("source") or "")):
            buckets.setdefault((net, phase), []).append(float(item["hours"]))
    rows: list[dict] = []
    for (net, phase), values in sorted(buckets.items()):
        rows.append({"network": net, "phase": phase, "events": len(values),
                     "median_hours": round(median(values), 2),
                     "p90_hours": round(_percentile(values, 0.9), 2)})
    return rows


def measure(db: str, *, phase: str | None = None) -> dict:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        columns = {str(col[1]) for col in connection.execute("PRAGMA table_info(intel_event)")}
        extra_select = ", extra_json" if "extra_json" in columns else ""
        sql = ("SELECT event_id, source_id, source_published_at, event_date, first_detected_at,"
               f" discovery_phase, title{extra_select} FROM intel_event")
        params: tuple = ()
        rows = connection.execute(sql, params).fetchall()
    finally:
        connection.close()

    per_source: dict[str, list[float]] = defaultdict(list)
    phases = Counter()
    negative: list[dict] = []
    samples: list[dict] = []
    global _OFFSETS
    _OFFSETS = _declared_offsets()
    unmeasured = 0
    corrected_rows: list[dict] = []
    after_detection: list[dict] = []
    from medradar.intelligence.events.window import phase_for_event
    for row in rows:
        # The disclosure clock, not the event clock: `event_date` for a procurement award is the contract start,
        # which can be years before the award was published (measured: three such rows produced a 35,250 h "latency").
        hours = _hours(row["source_published_at"] or row["event_date"], row["first_detected_at"])
        if hours is None:
            unmeasured += 1
            continue
        # 旧行纠正：负时延若能被某个源声明的偏移解释，就按**那个偏移**修正并计数，
        # 同时保留原始值，报告里写清"纠正了 N 条"。不许悄悄改，也不许把负值算进中位数。
        offset = _OFFSETS.get(str(row["source_id"]))
        if hours < 0 and offset:
            corrected = hours + float(offset)
            if corrected >= 0:
                corrected_rows.append({"event_id": row["event_id"], "source": row["source_id"],
                                       "raw_hours": round(hours, 2), "corrected_hours": round(corrected, 2),
                                       "offset_hours": offset})
                hours = corrected
        effective_phase = phase_for_event(row["source_id"], hours)
        phases[effective_phase] += 1
        if phase and effective_phase != phase:
            continue
        per_source[row["source_id"]].append(hours)
        item = {"event_id": row["event_id"], "source": row["source_id"], "hours": round(hours, 2),
                "published": str(row["source_published_at"] or row["event_date"])[:19],
                "detected": str(row["first_detected_at"])[:19], "title": (row["title"] or "")[:70],
                "phase": effective_phase}
        if hours < 0:
            if "extra_json" in row.keys() and _is_fpds_lower_bound(row["source_id"], row["extra_json"]):
                after_detection.append({**item, "basis": "lower_bound_from_fpds_last_modified"})
            else:
                negative.append(item)
        samples.append(item)

    def summary(values: list[float]) -> dict:
        return {"events": len(values),
                "median_hours": round(median(values), 2) if values else None,
                "p90_hours": round(_percentile(values, 0.9), 2) if values else None,
                "min_hours": round(min(values), 2) if values else None,
                "max_hours": round(max(values), 2) if values else None}

    # 负时延不是速度，是时钟不一致（我们先看见、它后被发布）。把它算进中位数会让一个 bug 变成成绩，
    # 所以 LIVE 的统计排除它们、单独列出；总数与剔除数都印出来，不隐藏。
    live = [row["hours"] for row in samples if row["phase"] == "live" and row["hours"] >= 0]
    live_all = [row["hours"] for row in samples if row["phase"] == "live"]
    backfill = [row["hours"] for row in samples if row["phase"] == "backfill" and row["hours"] >= 0]
    return {
        "events": len(rows),
        "phases": dict(phases),
        "unmeasurable": unmeasured,
        "live": summary(live),
        "live_including_clock_disagreements": summary(live_all),
        "backfill": summary(backfill),
        "by_source": [dict(source=source, **summary(values))
                      for source, values in sorted(per_source.items(),
                                                   key=lambda kv: -len(kv[1]))],
        # 旧行按源声明时区纠正的条目必须回到报告里：main() 只在 `corrected` 存在时打印
        # 「已按源声明时区纠正 N 条旧行」。此前 corrected_rows 收集了却没放进返回值，
        # 于是文本报告那段是死代码、--json 也看不到哪些行被改过。
        "corrected": corrected_rows,
        "negative": sorted(negative, key=lambda item: item["hours"]),
        "source_timestamps_after_detection": sorted(after_detection, key=lambda item: item["hours"]),
        "fastest": sorted(samples, key=lambda item: item["hours"])[:10],
        "by_network": by_network(samples),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--phase", choices=("live", "backfill"), default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = measure(args.db, phase=args.phase)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0

    print(f"发现时延（披露时钟 = source_published_at，缺则 event_date）· {report['events']:,} 条事件")
    print(f"  相位: {report['phases']} · 无法测量 {report['unmeasurable']} 条")
    for name in ("live", "backfill"):
        part = report[name]
        if part["events"]:
            print(f"  {name:<9} n={part['events']:<5} 中位 {part['median_hours']:>9.2f}h · "
                  f"p90 {part['p90_hours']:>8.2f}h · 最快 {part['min_hours']:>7.2f}h")
    print(f"\n  {'source':<26}{'n':>6}{'median h':>10}{'p90 h':>9}{'min h':>9}")
    for row in report["by_source"]:
        print(f"  {row['source'][:25]:<26}{row['events']:>6}{row['median_hours']:>10.2f}"
              f"{row['p90_hours']:>9.2f}{row['min_hours']:>9.2f}")
    if report["negative"]:
        print()
        print("  **负时延 %d 条**（我们先看见、它后被发布）——纠正后仍为负，说明时钟真的错位了：" % len(report["negative"]))
        for item in report["negative"]:
            print("   %7.2fh  %-22s 发布 %s 看见 %s" % (item["hours"], item["source"], item["published"], item["detected"]))
    if report.get("source_timestamps_after_detection"):
        print()
        print("  **来源记录修改时间晚于首次观测 %d 条**（FPDS last_modified 下界，不是时钟故障；不计入 live 中位）："
              % len(report["source_timestamps_after_detection"]))
        for item in report["source_timestamps_after_detection"]:
            print("   %7.2fh  %-22s 记录时间 %s 首次观测 %s" % (
                item["hours"], item["source"], item["published"], item["detected"]))
    if report.get("corrected"):
        print()
        print("  **已按源声明时区纠正 %d 条旧行**（数据未被改写，只在读数时修正）：" % len(report["corrected"]))
        for row in report["corrected"]:
            print("   %7.2fh -> %7.2fh  %-22s 偏移 +%sh" % (row["raw_hours"], row["corrected_hours"],
                                                             row["source"], row["offset_hours"]))
    if report.get("by_network"):
        print()
        print("  **按网络 x 相位**（目标函数只在 live 相位成立；backfill 量的是源自己的滞后）")
        print("  %-10s%-10s%7s%12s%12s" % ("网络", "相位", "n", "中位 h", "p90 h"))
        for row in report["by_network"]:
            print("  %-10s%-10s%7d%12.2f%12.2f" % (row["network"], row["phase"],
                                                    row["events"], row["median_hours"], row["p90_hours"]))
        live = [row for row in report["by_network"] if row["phase"] == "live"]
        if live:
            thin = sorted(live, key=lambda r: r["events"])[:3]
            detail = "、".join("%s（n=%d）" % (r["network"], r["events"]) for r in thin)
            print("  live 样本最少的网络：" + detail)
    return 0


if __name__ == "__main__":
    sys.exit(main())
