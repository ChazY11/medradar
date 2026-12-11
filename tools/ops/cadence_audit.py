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
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: 实际间隔超过声明节奏这么多倍就算 UNDER-RUN。2 倍留出抖动空间：6h 声明跑到 7h 是正常排队。
UNDER_RUN_FACTOR = 2.0

#: 至少要看到这么多次运行才敢下判断。
MIN_RUNS_TO_JUDGE = 3

#: 事件链的伞形标签：`openfda_recall` 这类子源没有自己的链，它们的行随 `openfda` 一次运行写三条。
#: 唯一一份定义在 `medradar/intelligence/events/steps.py`（R48）：R44 教会了本工具这条映射，两轮后
#: `verification_coverage` 需要同一条事实却没有它，差点把整片新闻源的陈旧判成「上游安静」。
from medradar.intelligence.events.steps import STEP_OF_SOURCE as UMBRELLA


def _moment(value: object) -> datetime | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def events_path(path: str | Path, *, collapse_hours: float = 1.0) -> dict:
    """Run intervals from `events_scan.jsonl` - the chain that actually writes `intel_event`.

    A chain run writes one row per sub-source, so consecutive rows are seconds apart. The interval must be computed
    per **chain**, not per row: taking every row gives a median of 0.4 h and says nothing about how often the chain
    runs.
    """
    target = Path(str(path))
    if not target.is_file():
        return {"available": False, "sources": {}, "umbrella": dict(UMBRELLA)}
    series: dict[str, list[datetime]] = {}
    for line in target.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        label = str(row.get("source") or "")
        stamp = _moment(row.get("at"))
        if label and stamp is not None:
            series.setdefault(label, []).append(stamp)
    out: dict[str, dict] = {}
    for label, stamps in series.items():
        stamps.sort()
        # **Collapse bursts.** A manual run, a retry, or a chain invoked twice in a row writes several rows minutes
        # apart; taking them as separate runs produced a "0.37 h cadence" on 2026-12-11 that was really my own
        # testing. Anything inside collapse_hours counts as one run.
        collapsed: list[datetime] = []
        for stamp in stamps:
            if not collapsed or (stamp - collapsed[-1]).total_seconds() > collapse_hours * 3600:
                collapsed.append(stamp)
        gaps = [(b - a).total_seconds() / 3600 for a, b in zip(collapsed, collapsed[1:])]
        out[label] = {"runs": len(collapsed),
                      "raw_rows": len(stamps),
                      "median_hours": round(median(gaps), 2) if gaps else None}
    return {"available": True, "sources": out, "umbrella": dict(UMBRELLA)}



def audit(db: str, *, runs: int = 60, events_scan: str | Path | None = None) -> dict:
    """Both paths, per source. The verdict follows the path that produces `intel_event`.

    R43's mistake is fixed here rather than only in prose: a source can be UNDER-RUN on the ledger sync and on
    schedule for events, and it was the event cadence that R43 quoted as a whole.
    """
    scan = events_path(events_scan) if events_scan else {"available": False, "sources": {}, "umbrella": dict(UMBRELLA)}
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        declared = {str(row["source_id"]): row["cadence_hours"]
                    for row in connection.execute("select source_id, cadence_hours from source_state")}
        sources = [str(row[0]) for row in connection.execute("select distinct source from sync_run")]
        rows = []
        for source in sorted(set(sources) | set(declared)):
            stamps = [_moment(row[0]) for row in connection.execute(
                "select started_at from sync_run where source=? order by started_at desc limit ?",
                (source, int(runs)))]
            stamps = [stamp for stamp in stamps if stamp is not None]
            gaps = [(a - b).total_seconds() / 3600 for a, b in zip(stamps, stamps[1:])]
            actual = median(gaps) if gaps else None
            want = declared.get(source)

            # The events path: a sub-source rides its umbrella chain.
            label = UMBRELLA.get(source, source)
            chain = (scan.get("sources") or {}).get(label) or {}
            events_hours = chain.get("median_hours")
            events_runs = int(chain.get("runs") or 0)

            def _verdict(hours: float | None, seen: int) -> str:
                if hours is None or not want or seen < MIN_RUNS_TO_JUDGE:
                    return "UNKNOWN"
                if hours > float(want) * UNDER_RUN_FACTOR:
                    return "UNDER-RUN"
                if hours > float(want) * 1.5:
                    return "SLOW"
                return "OK"

            ledger_verdict = _verdict(actual, len(stamps))
            events_verdict = _verdict(events_hours, events_runs)
            rows.append({
                "source": source,
                "declared_hours": float(want) if want else None,
                "actual_hours": round(actual, 1) if actual is not None else None,
                "ratio": round(actual / float(want), 1) if (actual and want) else None,
                "runs_seen": len(stamps),
                "ledger_verdict": ledger_verdict,
                "events_path_hours": events_hours,
                "events_runs": events_runs,
                "events_verdict": events_verdict,
                # The reader sees events; when we have evidence for that path, it decides.
                "verdict": events_verdict if events_verdict != "UNKNOWN" else ledger_verdict,
            })
    finally:
        connection.close()
    rows.sort(key=lambda item: (-(item["ratio"] or 0), item["source"]))
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runs_window": int(runs),
        "events_scan": bool(scan.get("available")),
        "under_run": [row["source"] for row in rows if row["verdict"] == "UNDER-RUN"],
        "ledger_under_run": [row["source"] for row in rows if row["ledger_verdict"] == "UNDER-RUN"],
        "unjudgeable": [row["source"] for row in rows if row["verdict"] == "UNKNOWN"],
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--runs", type=int, default=60)
    parser.add_argument("--events-scan", default="/srv/medradar/data/radar/events_scan.jsonl",
                        help="事件链的运行日志；给了它才判得出「产生读者可见输出那条路」的节奏")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = audit(args.db, runs=args.runs, events_scan=args.events_scan)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"节奏审计 · 依据 sync_run 的实际运行间隔 · {report['checked_at']}")
    print(f"  {'source':<24}{'declared':>9}{'ledger h':>9}{'events h':>9}  ledger / events")
    for row in report["rows"]:
        print(f"  {row['source'][:23]:<24}{str(row['declared_hours']):>9}"
              f"{str(row['actual_hours']):>9}{str(row['events_path_hours']):>9}  "
              f"{row['ledger_verdict']} / {row['events_verdict']}")
    print("  读者看的是事件；两列都印出来，是因为**它们属于两个调度器**（sync_run = 台账同步，"
          "events_scan = 事件链）。只说一个「实际节奏」而不说哪条，就是 R43 那个错误。")
    if report["under_run"]:
        print(f"\n  **跑得比声明稀疏**：{report['under_run']}"
              f"\n  声明节奏是产品对读者的承诺；实际间隔是读者真正等的时间。差 2 倍以上就该改声明或改调度。")
    if report["unjudgeable"]:
        print(f"  无法判定（sync_run 里运行次数少于 {MIN_RUNS_TO_JUDGE} 次）：{report['unjudgeable']}"
              f"\n  两点之间的间隔不是节奏，是巧合；先让它们多跑几轮再判。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
