#!/usr/bin/env python3
"""Which sources claim a cadence they are not keeping?

R110 found that 「节奏 2.0h」 was a *configuration* while the run history showed the source had barely run. That is the
silence L5 needs to catch: a source can stop delivering while every dashboard still says `enabled`.

判据写死，三条都看：

    never-ran   从未成功过（`last_success_check_at` 为空）而 `enabled=1`
    silent      距最后一次成功的时长 > 4 × 配置节奏
    late        距最后一次成功的时长 > 2 × 配置节奏（还没到 silent，但已经不正常）
    ok          其余

**只在 `enabled=1` 的来源上判定**：停用的来源沉默是设计，不是故障。`access_state` 明确标 BLOCKED 的单独列出，
因为那类沉默有已知原因（R110 的教训：配置不是观测，同样地，状态标签也不是观测）。

用法：
    python tools/ops/source_silence_audit.py
    python tools/ops/source_silence_audit.py --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
import sys
from datetime import datetime, timezone

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"

LATE = 2.0
SILENT = 4.0


def verdict(*, enabled: bool, cadence_hours: float | None, age_hours: float | None,
            observed_gap_hours: float | None = None) -> str:
    """One label per source. Disabled sources are never judged - silence is their design.

    **两个信号都要看。** last_success_check_at 会被别的路径刷新：实测 2026-12-12，openfda_510k 的
    「距上次成功 1 小时」很新，可它 **一条 OK 的 sync_run 都没有**；openfda_maude 的 success 同样很新，
    而运行历史里相邻两次 OK 相隔 **305 小时**（配置 2 小时）。只看时间戳会把这些来源判成健康——
    这正是 R110「配置不是观测」的同一件事，换了个字段。
    """
    if not enabled:
        return "disabled"
    if cadence_hours is None or cadence_hours <= 0:
        return "no-cadence"
    if age_hours is None:
        return "never-ran"
    if age_hours > SILENT * cadence_hours:
        return "silent"
    if observed_gap_hours is not None and observed_gap_hours > SILENT * cadence_hours:
        # 时间戳新、但运行历史说明它很久才真跑一次。
        return "stale-history"
    if age_hours > LATE * cadence_hours:
        return "late"
    if observed_gap_hours is None:
        # 既没运行历史、时间戳又新：无法判断它在按节奏跑。
        return "no-history"
    return "ok"


def cause(*, verdict_label: str, runs_total: int, last_status: str | None,
          failure_kind: str | None, checked_age_hours: float | None = None,
          cadence_hours: float | None = None) -> str:
    """**为什么静默**——从记录里读，不靠推测。

    实测 2026-12-12：7 个被判有问题的来源分成了两类完全不同的情况——
    
ews_medcity / health_canada **一条 sync_run 都没有**（从来没被调度过），
    而 draeger_official 有 7 次 OK + 1 次 FAILED（403 拒绝访问）。**两者的处理方式完全相反**：
    前者要补调度，后者不该再打（局里明确拒绝），混成一个「静默」会让我们去修错的东西。
    """
    if verdict_label in ("ok", "disabled"):
        return "none"
    # **sync_run 不是心跳。** 实测 2026-12-12：四个 openfda 来源每 2 小时被调度一次，
    # last_checked_at 一直是新的，可它们 **一条 sync_run 也没有**——因为一次「检查了但没有新记录」
    # 的运行不会留下 sync_run 行。把「没有 sync_run」读成「没被调度」，就会去修一个不存在的调度问题。
    recently_checked = (checked_age_hours is not None and cadence_hours
                        and checked_age_hours <= 2 * cadence_hours)
    if runs_total == 0:
        return "checked-but-empty" if recently_checked else "never-scheduled"
    if last_status and last_status != "OK" and failure_kind:
        return f"failing:{failure_kind}"
    if last_status and last_status != "OK":
        return "failing:unknown"
    if recently_checked:
        # 有历史、最近也被检查过，只是那几次检查没有产出：与「调度停了」不是同一件事。
        return "checked-but-empty"
    return "stopped-scheduled"


def _parse(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        return datetime.fromisoformat(str(text).replace("Z", "+00:00"))
    except ValueError:
        return None


def audit(radar: str = DEFAULT_RADAR, *, now: datetime | None = None) -> list[dict]:
    moment = now or datetime.now(timezone.utc)
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        sources = connection.execute(
            "SELECT source_id, label, cadence_hours, enabled, access_state, access_reason,"
            " last_checked_at, last_success_check_at, last_failure_at, consecutive_failures"
            " FROM source_state ORDER BY source_id").fetchall()
        # `last_checked_at` 是「调度有没有碰它」，`last_success_check_at` 是「有没有成功」；两者要一起读。
        runs: dict[str, list[str]] = {}
        for row in connection.execute(
                "SELECT source, started_at FROM sync_run WHERE status = 'OK'"
                " ORDER BY started_at DESC"):
            runs.setdefault(str(row["source"]), []).append(str(row["started_at"]))
        # 全状态运行历史与最近一次失败的类型：判断「没被调度」还是「被拒/报错」要用到。
        totals: dict[str, int] = {}
        latest_status: dict[str, str] = {}
        latest_kind: dict[str, str] = {}
        for row in connection.execute(
                "SELECT source, status, errors_json, started_at FROM sync_run"
                " ORDER BY started_at"):
            source_name = str(row["source"])
            totals[source_name] = totals.get(source_name, 0) + 1
            latest_status[source_name] = str(row["status"] or "")
            kind = None
            try:
                errors = json.loads(row["errors_json"] or "[]")
                if errors:
                    kind = str(errors[0].get("kind") or "")
            except (TypeError, ValueError):
                kind = None
            latest_kind[source_name] = kind or ""
    finally:
        connection.close()

    out = []
    for source in sources:
        cadence = source["cadence_hours"]
        last = _parse(source["last_success_check_at"])
        age = ((moment - last).total_seconds() / 3600) if last else None
        stamps = [_parse(value) for value in runs.get(str(source["source_id"]), [])[:20]]
        stamps = [stamp for stamp in stamps if stamp]
        gaps = [(stamps[index] - stamps[index + 1]).total_seconds() / 3600
                for index in range(len(stamps) - 1)]
        out.append({
            "source": str(source["source_id"]),
            "enabled": bool(source["enabled"]),
            "access_state": str(source["access_state"] or ""),
            "cadence_hours": cadence,
            "age_hours": (round(age, 1) if age is not None else None),
            "ratio": (round(age / cadence, 1) if (age is not None and cadence) else None),
            "runs_ok": len(runs.get(str(source["source_id"]), [])),
            "observed_gap_hours": (round(statistics.median(gaps), 2) if gaps else None),
            "consecutive_failures": int(source["consecutive_failures"] or 0),
            "verdict": verdict(
                enabled=bool(source["enabled"]), cadence_hours=cadence, age_hours=age,
                observed_gap_hours=(statistics.median(gaps) if gaps else None)),
            "runs_total": totals.get(str(source["source_id"]), 0),
            "last_status": latest_status.get(str(source["source_id"]), ""),
            "checked_age_hours": (round(((moment - _parse(source["last_checked_at"]))
                                          .total_seconds() / 3600), 1)
                                   if _parse(source["last_checked_at"]) else None),
            "cause": cause(
                verdict_label=verdict(
                    enabled=bool(source["enabled"]), cadence_hours=cadence, age_hours=age,
                    observed_gap_hours=(statistics.median(gaps) if gaps else None)),
                runs_total=totals.get(str(source["source_id"]), 0),
                last_status=latest_status.get(str(source["source_id"])),
                failure_kind=latest_kind.get(str(source["source_id"])) or None,
                checked_age_hours=(((moment - _parse(source["last_checked_at"])).total_seconds() / 3600)
                                   if _parse(source["last_checked_at"]) else None),
                cadence_hours=cadence),
        })
    out.sort(key=lambda row: (-(row["ratio"] or 0), row["source"]))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    rows = audit(args.radar)
    if args.json:
        print(json.dumps({"sources": rows}, ensure_ascii=False, indent=2))
        return 0
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["verdict"]] = counts.get(row["verdict"], 0) + 1
    print(f"来源静默审计 · {len(rows)} 个来源 · " + " · ".join(f"{key} {value}" for key, value in sorted(counts.items())))
    print(f"  {'来源':<24}{'判定':<12}{'距上次成功':>10}{'倍数':>7}{'配置':>7}{'实测间隔':>9}{'OK次':>6}")
    for row in rows:
        age = f"{row['age_hours']:.0f}h" if row["age_hours"] is not None else "—"
        ratio = f"{row['ratio']:.1f}×" if row["ratio"] is not None else "—"
        gap = f"{row['observed_gap_hours']}h" if row["observed_gap_hours"] else "—"
        print(f"  {row['source']:<24}{row['verdict']:<12}{age:>10}{ratio:>7}"
              f"{(str(row['cadence_hours']) + 'h') if row['cadence_hours'] else '—':>7}{gap:>9}{row['runs_ok']:>6}")
    broken = [row for row in rows
              if row["verdict"] in ("silent", "never-ran", "late", "stale-history")]
    if broken:
        print("\n  需要处理的来源（配置在跑，实际没在跑）：")
        for row in broken:
            print(f"    {row['source']}: {row['verdict']} · {row['cause']} · 距上次成功 {row['age_hours']}h · "
                  f"配置 {row['cadence_hours']}h · 运行 {row['runs_ok']}/{row['runs_total']} 次")
    return 0


if __name__ == "__main__":
    sys.exit(main())
