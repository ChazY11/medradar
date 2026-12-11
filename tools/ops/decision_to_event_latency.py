#!/usr/bin/env python3
"""L4 cross-source: how long after the agency decides does the decision become visible as an event?

**这是本系列第一个真正的跨源指标。** 此前所有轮次都在打磨单一来源的覆盖率；这个指标要两个来源对得上才算数：

* 一侧是 `fda_letter_fact.decision_date` —— 从 FDA 原文里读到的**决定日期**；
* 另一侧是 `intel_event.event_date` —— 事件流里这条批准**被记录到的日期**。

两者相减就是「监管动作 → 公开可见」的时延。**同编号才算配对**：`regulatory_approval` 事件的标题里带 `K######` / `P######`，
只有编号与 `fda_letter_fact` 一致才纳入，不做厂商名模糊匹配（那会把别的器械算进来）。

判读纪律：

* 时延为**负**表示事件日期早于信上日期——那不是「我们更快」，而是两个日期口径不同（例如事件取公告日、信取签署日），
  必须如实计入并单列；
* 配对数少于 30 时不给「分布」，只给逐条，且写明样本不足（本系列对 n 的一贯做法）。

用法：
    python tools/ops/decision_to_event_latency.py
    python tools/ops/decision_to_event_latency.py --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics
import sys
from datetime import date

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"

SUBJECT = re.compile(r"\b([PK]\d{6})\b")
MONTHS = {name: index for index, name in enumerate(
    ("January", "February", "March", "April", "May", "June", "July", "August",
     "September", "October", "November", "December"), start=1)}


def subject_of(title: str) -> str | None:
    """The approval number an event title names, or None. No manufacturer matching."""
    match = SUBJECT.search(title or "")
    return match.group(1) if match else None


def parse_letter_date(text: str | None) -> date | None:
    """`October 29, 2026` -> date. Returns None rather than guessing at another format."""
    if not text:
        return None
    match = re.fullmatch(r"\s*([A-Za-z]+)\s+(\d{1,2}),\s*(\d{4})\s*", text)
    if not match or match.group(1) not in MONTHS:
        return None
    return date(int(match.group(3)), MONTHS[match.group(1)], int(match.group(2)))


def parse_iso(text: str | None) -> date | None:
    if not text:
        return None
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def pairs(radar: str, reference: str) -> list[dict]:
    """One row per (subject, event) where both dates parse and the subject matches exactly."""
    letters: dict[str, date] = {}
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    try:
        for product, when in connection.execute(
                "SELECT product_id, decision_date FROM fda_letter_fact"):
            parsed = parse_letter_date(when)
            if parsed:
                letters[str(product)] = parsed
    except sqlite3.OperationalError:
        return []
    finally:
        connection.close()

    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT event_id, title, event_date, first_detected_at FROM intel_event"
            " WHERE event_type = 'regulatory_approval'").fetchall()
    finally:
        connection.close()

    out = []
    for row in rows:
        subject = subject_of(str(row["title"] or ""))
        decided = letters.get(subject) if subject else None
        event_date = parse_iso(row["event_date"])
        detected = parse_iso(row["first_detected_at"])
        if not (subject and decided and event_date and detected):
            continue
        out.append({"subject": subject, "event_id": str(row["event_id"]),
                    "decided": decided.isoformat(), "event_date": event_date.isoformat(),
                    "detected": detected.isoformat(),
                    "decision_to_event_days": (event_date - decided).days,
                    "event_to_detected_days": (detected - event_date).days})
    return out


def summarise(rows: list[dict]) -> dict:
    latencies = [row["decision_to_event_days"] for row in rows]
    detections = [row["event_to_detected_days"] for row in rows]
    out = {"pairs": len(rows),
           "negative": sum(1 for value in latencies if value < 0),
           "zero": sum(1 for value in latencies if value == 0)}
    if latencies:
        out.update({
            "decision_to_event": {
                "min": min(latencies), "max": max(latencies),
                "median": statistics.median(latencies),
                "mean": round(statistics.fmean(latencies), 2)},
        })
    if detections:
        out["event_to_detected"] = {
            "min": min(detections), "max": max(detections),
            "median": statistics.median(detections),
            "mean": round(statistics.fmean(detections), 2)}
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    rows = pairs(args.radar, args.reference)
    summary = summarise(rows)
    if args.json:
        print(json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2))
        return 0
    print(f"决定到事件的时延 · 配对 {summary['pairs']} 条（同编号严格匹配，不做厂商名模糊匹配）")
    if not rows:
        print("  没有可配对的行：`fda_letter_fact` 与 `regulatory_approval` 事件的编号没有交集。")
        return 0
    if summary["pairs"] < 30:
        print("  样本不足 30，不给分布，逐条列出：")
        for row in rows[:20]:
            print(f"    {row['subject']:<9}{row['decided']} → {row['event_date']} "
                  f"= {row['decision_to_event_days']:+d} 天 · 检测 {row['event_to_detected_days']:+d} 天")
    else:
        span = summary["decision_to_event"]
        print(f"  决定→事件：中位 {span['median']:.0f} 天 · 均值 {span['mean']} · 范围 {span['min']:+d}..{span['max']:+d}")
        print(f"  其中负数 {summary['negative']} 条（事件日期早于信上日期：两个口径不同，不是我们更快）")
    if summary.get("event_to_detected"):
        span = summary["event_to_detected"]
        print(f"  事件→我们看见：中位 {span['median']:.0f} 天 · 范围 {span['min']:+d}..{span['max']:+d}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
