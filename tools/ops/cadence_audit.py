#!/usr/bin/env python3
"""节奏审计：声明的抓取节奏 vs `sync_run` 里真正发生的间隔。

**为什么可信度只认 `sync_run`。** R42 把摄取时延拆成「新记录 20.81h / 补课 849h」之后，问题变成「这 20 小时花在哪」。
第一版我用「observation 里不同到达时刻之间的间隔」当运行间隔，结果立刻出错：批量装载的源（recall/MAUDE）
一天只写一批，看起来像「8 天没跑」；而**跑了但没取到新东西的源根本不留下痕迹**。
`sync_run` 记的是**每一次运行**，不是每一次产出——只有它能回答「跑得多勤」。

实测 2026-12-11：

    openfda_recall   声明 2h   · 实际 24h   -> UNDER-RUN（差 12 倍）
    crossref         声明 12h  · 实际 12.1h  -> ok
    pubmed           声明 6h   · 实际 6.1h   -> ok
    philips_official 声明 12h  · 实际 12h    -> ok（它安静是站点没新内容，不是没跑）

**诚实的边界**：`cninfo_announcements`、`hkex_news`、`sec_edgar` 这类**只写事件、不写台账**的扫描器不在
`sync_run` 里（R39 已记录这个架构差异），所以本工具对它们只能说「无法判定」，不能猜。

只读。用法：

    python tools/ops/cadence_audit.py
    python tools/ops/cadence_audit.py --json
    python tools/ops/cadence_audit.py --runs 100
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from statistics import median

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: 实际间隔超过声明节奏这么多倍就算 UNDER-RUN。2 倍留出抖动空间：6h 声明跑到 7h 是正常排队。
UNDER_RUN_FACTOR = 2.0

#: 至少要看到这么多次运行才敢下判断。实测 2026-12-11：openfda_maude 只有 2 次运行，算出的「305 小时间隔」
#: 只是两个点之间的差——一个两点结论比没有结论更危险，因为它看起来像测量。
MIN_RUNS_TO_JUDGE = 3


def _moment(value: object) -> datetime | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def audit(db: str, *, runs: int = 60) -> dict:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        declared = {str(row["source_id"]): row["cadence_hours"]
                    for row in connection.execute("select source_id, cadence_hours from source_state")}
        sources = [str(row[0]) for row in connection.execute("select distinct source from sync_run")]
        rows = []
        for source in sorted(sources):
            stamps = [_moment(row[0]) for row in connection.execute(
                "select started_at from sync_run where source=? order by started_at desc limit ?",
                (source, int(runs)))]
            stamps = [stamp for stamp in stamps if stamp is not None]
            gaps = [(a - b).total_seconds() / 3600 for a, b in zip(stamps, stamps[1:])]
            actual = median(gaps) if gaps else None
            want = declared.get(source)
            if actual is None or not want or len(stamps) < MIN_RUNS_TO_JUDGE:
                verdict = "UNKNOWN"
            elif actual > want * UNDER_RUN_FACTOR:
                verdict = "UNDER-RUN"
            elif actual > want * 1.5:
                verdict = "SLOW"
            else:
                verdict = "OK"
            rows.append({
                "source": source,
                "declared_hours": float(want) if want else None,
                "actual_hours": round(actual, 1) if actual is not None else None,
                "ratio": round(actual / float(want), 1) if (actual and want) else None,
                "runs_seen": len(stamps),
                "verdict": verdict,
            })
    finally:
        connection.close()
    rows.sort(key=lambda item: (-(item["ratio"] or 0), item["source"]))
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runs_window": int(runs),
        "under_run": [row["source"] for row in rows if row["verdict"] == "UNDER-RUN"],
        "unjudgeable": [row["source"] for row in rows if row["verdict"] == "UNKNOWN"],
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--runs", type=int, default=60)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = audit(args.db, runs=args.runs)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"节奏审计 · 依据 sync_run 的实际运行间隔 · {report['checked_at']}")
    print(f"  {'source':<24}{'declared h':>11}{'actual h':>10}{'ratio':>7}{'runs':>6}  verdict")
    for row in report["rows"]:
        print(f"  {row['source'][:23]:<24}{str(row['declared_hours']):>11}"
              f"{str(row['actual_hours']):>10}{str(row['ratio']):>7}{row['runs_seen']:>6}  {row['verdict']}")
    if report["under_run"]:
        print(f"\n  **跑得比声明稀疏**：{report['under_run']}"
              f"\n  声明节奏是产品对读者的承诺；实际间隔是读者真正等的时间。差 2 倍以上就该改声明或改调度。")
    if report["unjudgeable"]:
        print(f"  无法判定（sync_run 里运行次数少于 {MIN_RUNS_TO_JUDGE} 次）：{report['unjudgeable']}"
              f"\n  两点之间的间隔不是节奏，是巧合；先让它们多跑几轮再判。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
