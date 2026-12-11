#!/usr/bin/env python3
"""产出速率：哪个源还在供货，哪个已经不出声了。

**为什么不是看事件数。** 事件表只有七天历史（全部事件都是 12-06 之后首次发现的），按事件算「每天多少」
对每个源都等于「它的全部」。真正的信号在 `observation` 表：那是**每次抓取看到新记录**留下的痕迹，
82,839 行，跨源跨月。

实测 2026-12-11：

    openfda_maude      33,643 条 · 48h 内 6,722 · 最后 0.6 天前   -> 在供货
    openfda_recall      6,795 条 · 48h 内     0 · 最后 6.2 天前   -> 静默
    openfda_pma           999 条 · 48h 内     0 · 最后 6.1 天前   -> 静默
    draeger_official       31 条 · 48h 内     0 · 最后 24.1 天前  -> 早已停摆

**判据不用「48 小时没动就报警」**，那会把周更的源全报成故障。用**来源自己的节奏**：

    expected_gap = 最近 30 天里，该源「有新增的那些天」之间间隔的中位数
    静默 = 距上次新增 > max(2 天, 3 × expected_gap)

于是周更的源安静 6 天不算事，日更的源安静 4 天就该响。**一个按节奏判断的告警，才有人愿意看。**

只读。用法：

    python tools/ops/source_throughput.py
    python tools/ops/source_throughput.py --json
    python tools/ops/source_throughput.py --window 30
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone
from statistics import median

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: 快照类来源：它们本来就只抓一次全量，之后只在有变化时更新，不该按「每天新增」评判。
SNAPSHOT_SOURCES = frozenset({"openfda_device"})

#: 静默判定的下限：任何源安静超过这么久都值得看一眼，即使它本来就很慢。
MIN_SILENT_DAYS = 2.0

#: 没有节奏数据时（只做过一次批量装载、或新增天数太少）用什么节奏。
#:
#: **不能给 None。** 实测 2026-12-11 第一版：`draeger_official` 已经安静 24.1 天，却因为没有 cadence 而
#: 永远不可能被判成 SILENT——我们对一个源知道得越少，它反而越安全，这正好是反的。没有证据时用保守的默认值
#: （一周），并在输出里标 `*`：这个限值是默认的，不是量出来的。
DEFAULT_GAP_DAYS = 7.0


def _parse(value: object) -> datetime | None:
    if not value:
        return None
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def measure(db: str, *, window_days: int = 30, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT source, first_observed_at FROM observation"
            " WHERE first_observed_at IS NOT NULL").fetchall()
    except sqlite3.Error:
        rows = []
    finally:
        connection.close()

    by_source: dict[str, list[datetime]] = {}
    for row in rows:
        moment = _parse(row["first_observed_at"])
        if moment is not None:
            by_source.setdefault(str(row["source"]), []).append(moment)

    report = []
    for source, moments in by_source.items():
        moments.sort()
        last = moments[-1]
        days_since = (now - last).total_seconds() / 86400.0
        recent = [moment for moment in moments
                  if (now - moment).total_seconds() <= window_days * 86400]
        in_48h = sum(1 for moment in moments if (now - moment).total_seconds() <= 2 * 86400)

        # Cadence: the median gap between consecutive *distinct observation days* inside the window.
        days = sorted({moment.date() for moment in recent})
        gaps = [(b - a).days for a, b in zip(days, days[1:])]
        expected_gap = float(median(gaps)) if gaps else None
        gap_is_default = expected_gap is None
        if gap_is_default:
            expected_gap = DEFAULT_GAP_DAYS
        silent_after = max(MIN_SILENT_DAYS, 3.0 * expected_gap)

        if source in SNAPSHOT_SOURCES:
            verdict = "SNAPSHOT"
        elif in_48h:
            verdict = "SUPPLYING"
        elif days_since > silent_after:
            verdict = "SILENT"
        elif days_since > MIN_SILENT_DAYS:
            verdict = "SLOW"
        else:
            verdict = "SUPPLYING"
        report.append({
            "source": source,
            "observations": len(moments),
            "last_48h": in_48h,
            "days_since_new": round(days_since, 1),
            "expected_gap_days": round(expected_gap, 1),
            "gap_is_default": gap_is_default,
            "silent_after_days": round(silent_after, 1),
            "last_observed_at": last.isoformat(timespec="seconds"),
            "verdict": verdict,
        })
    report.sort(key=lambda item: (-item["days_since_new"], item["source"]))
    return {
        "checked_at": now.isoformat(timespec="seconds"),
        "window_days": window_days,
        "sources": len(report),
        "silent": [item["source"] for item in report if item["verdict"] == "SILENT"],
        "rows": report,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--window", type=int, default=30)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = measure(args.db, window_days=args.window)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"产出速率 · {report['sources']} 个源 · 检查于 {report['checked_at']}")
    print(f"  {'source':<26}{'observations':>13}{'48h':>7}{'silent(d)':>11}{'cadence(d)':>12}{'limit(d)':>10}  verdict")
    for row in report["rows"]:
        cadence = f"{row['expected_gap_days']}{'*' if row['gap_is_default'] else ''}"
        print(f"  {row['source'][:25]:<26}{row['observations']:>13,}{row['last_48h']:>7}"
              f"{row['days_since_new']:>11}{cadence:>12}"
              f"{row['silent_after_days']:>10}  {row['verdict']}")
    if any(row["gap_is_default"] for row in report["rows"]):
        print("  * 节奏是默认的一周（该源新增天数太少，量不出自己的节奏），限值因此更保守。")
    if report["silent"]:
        print(f"\n  静默（超过自身节奏 3 倍）：{report['silent']}")
        print("  安静不等于坏掉：上游可能本来就慢；但**超过自己节奏**的安静要先解释。")
    else:
        print("\n  没有超出自身节奏的静默源。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
