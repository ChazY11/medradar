#!/usr/bin/env python3
"""两条可见性路径的实测：**它们不是一条链**，第一版把它们串起来算了一个假比例。

    A. 观测流   observation → observation_admission（HIGH_RELEVANCE 进 /radar 的 feed）
    B. 情报事件 intel_event（/intel 与 /radar 的事件视图）

实测 2026-12-11（30 天）证明两条路径互不相干：

    openfda_maude      33,643 obs   33,643 放行   83 事件
    openfda_device     13,883 obs   13,883 放行    0 事件
    uspto_patents       1,660 obs        0 放行  401 事件   ← 全部被排除，却出最多事件
    usaspending           608 obs        0 放行  304 事件

**放行 0 条的来源出了最多事件**，所以「放行 → 事件」不是一条链。第一版把 events/observations 叫
`reach` 并把三层摆成一条线，得到的是一串关于错误题目的正确数字。

而且真正与读者有关的是另一半：

    /api/radar/feed 默认 scope：total 321，前 30 条里 crossref 26 / preprints 3 / openalex 1（≈87% 文献）
    30 天事件：专利 401 · 510(k) 310 · usaspending 304 · PMA 221 · SEC 192 · 召回 106 …

读者看到的默认流几乎全是论文；事件页是监管、专利、采购。**两个世界，互不可见**——这是产品判断
（哪一条才是产品？），不是这里四舍五入能定的。

本工具因此只做三件事：两条路径分列、被排除样本抽样、以及**明确标注两者不可相除**。

只读。用法：

    python tools/ops/discovery_funnel.py --days 30
    python tools/ops/discovery_funnel.py --days 30 --source openfda_recall --samples 8
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"


def _ro(db: str) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def funnel(db: str, *, days: int = 30, source: str | None = None) -> list[dict]:
    """Per (source, record_type): observations, admitted, events, and the exclusion split."""
    since = f"-{int(days)} days"
    clause = " AND o.source = ?" if source else ""
    params: tuple = (since, source) if source else (since,)
    connection = _ro(db)
    try:
        rows = connection.execute(
            "SELECT o.source AS source, o.record_type AS record_type,"
            "       count(*) AS observations,"
            "       sum(CASE WHEN a.tier = 'HIGH_RELEVANCE' THEN 1 ELSE 0 END) AS admitted,"
            "       sum(CASE WHEN a.tier = 'LOW_RELEVANCE' THEN 1 ELSE 0 END) AS excluded_low,"
            "       sum(CASE WHEN a.tier = 'NEEDS_REVIEW' THEN 1 ELSE 0 END) AS review,"
            "       sum(CASE WHEN a.admission_seq IS NULL THEN 1 ELSE 0 END) AS unclassified"
            "  FROM observation o"
            "  LEFT JOIN observation_admission a ON a.observation_id = o.observation_id"
            " WHERE o.first_observed_at >= datetime('now', ?)" + clause +
            " GROUP BY o.source, o.record_type ORDER BY observations DESC",
            params).fetchall()
        events = {row["source_id"]: int(row["n"]) for row in connection.execute(
            "SELECT source_id, count(*) AS n FROM intel_event"
            " WHERE first_detected_at >= datetime('now', ?) GROUP BY source_id", (since,))}
    finally:
        connection.close()

    out = []
    for row in rows:
        item = dict(row)
        item["events"] = events.get(item["source"], 0)
        for key in ("admitted", "excluded_low", "review", "unclassified"):
            item[key] = int(item.get(key) or 0)
        # No ratio between the two paths. The first version computed one and it was a number about the wrong
        # question: sources with zero admitted observations produced the most events.
        out.append(item)
    return out


def excluded_samples(db: str, *, days: int = 30, source: str, limit: int = 8) -> list[dict]:
    """The records the rule threw away - the only way to judge whether the rule is right."""
    connection = _ro(db)
    try:
        rows = connection.execute(
            "SELECT o.title, o.record_type, o.first_observed_at, a.tier, a.score, a.reasons"
            "  FROM observation o JOIN observation_admission a ON a.observation_id = o.observation_id"
            " WHERE o.source = ? AND a.tier <> 'HIGH_RELEVANCE'"
            "   AND o.first_observed_at >= datetime('now', ?)"
            " ORDER BY o.first_observed_at DESC LIMIT ?",
            (source, f"-{int(days)} days", int(limit))).fetchall()
        return [dict(row) for row in rows]
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--source", default=None)
    parser.add_argument("--samples", type=int, default=0,
                        help="print this many excluded titles for --source")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    rows = funnel(args.db, days=args.days, source=args.source)
    if args.json:
        payload = {"window_days": args.days, "rows": rows}
        if args.source and args.samples:
            payload["excluded_samples"] = excluded_samples(
                args.db, days=args.days, source=args.source, limit=args.samples)
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0

    print(f"窗口 {args.days} 天 · 两条路径分列（不可相除：A 决定 /radar 观测流，B 决定事件页）")
    print(f"{'source':<26}{'record_type':<20}{'A:obs':>9}{'A:admitted':>11}{'A:excluded':>11}{'B:events':>9}")
    total_obs = total_adm = total_events = 0
    for row in rows:
        total_obs += row["observations"]
        total_adm += row["admitted"]
        total_events += row["events"]
        print(f"{row['source'][:25]:<26}{str(row['record_type'])[:19]:<20}"
              f"{row['observations']:>9,}{row['admitted']:>11,}{row['excluded_low']:>11,}"
              f"{row['events']:>9,}")
    print(f"{'合计':<26}{'':<20}{total_obs:>9,}{total_adm:>11,}{'':>11}{total_events:>9,}")

    if args.source and args.samples:
        print(f"\n被排除的样本（{args.source}）：")
        for sample in excluded_samples(args.db, days=args.days, source=args.source, limit=args.samples):
            reasons = (sample.get("reasons") or "")[:70]
            print(f"  [{sample['tier']:<14}] {str(sample['title'])[:80]}")
            print(f"                   {reasons}")
    print("\nA 与 B 是两条路径，**不要相除**：实测有来源 A 放行 0 条却产出最多事件。"
          "判断准入规则好坏看被排除的样本，不看任何比例。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
