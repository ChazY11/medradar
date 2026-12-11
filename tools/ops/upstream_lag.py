#!/usr/bin/env python3
"""上游滞后：我们是慢，还是上游本来就没发布？

**这一轮要回答的问题。** R31 把「发现时延」放上了页面，中位数显示监管源（510(k) 855h、召回 975h、MAUDE 1,455h）
全是 backfill。第一反应是「我们的窗口开太浅」，于是我去查了上游——用 openFDA 自己的排序取最新一条：

    openFDA 510(k)  sort=decision_date:desc  →  2026-11-29（K263887）
    我们台账里的最新 510(k)                   →  2026-11-29

**我们已经和上游齐平**：11-29 之后上游本身就没有新记录（2026-12-09/10/11 的查询返回 404 = 零结果；今天是 12-11）。
所以那 855 小时不是我慢，是**上游的发布滞后 + 我们的历史窗口**。

这个工具把这件事变成随时可查的：对每个源，取上游「最新一条」的日期，与台账里最新一条比，
给出**滞后天数**和判定：

    SAME     我们已经和上游齐平（差值 ≤ 1 天）
    BEHIND   上游有新记录而我们没有 → 这是我们的问题，要修抓取
    AHEAD    台账里比上游还新 → 上游删了或查询口径不同，要查

只读。用法：

    python tools/ops/upstream_lag.py
    python tools/ops/upstream_lag.py --json
    python tools/ops/upstream_lag.py --source openfda_510k
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: 每个源：台账里的 source_id、上游 URL 模板、日期字段、以及台账里用来比日期的列。
#: 只放**能一次问到「最新一条」**的端点——问不到就不猜。
SOURCES: tuple[dict[str, str], ...] = (
    {"source_id": "openfda_510k", "name": "FDA 510(k)",
     "url": "https://api.fda.gov/device/510k.json",
     "date_field": "decision_date", "sort": "decision_date:desc"},
    {"source_id": "openfda_pma", "name": "FDA PMA",
     "url": "https://api.fda.gov/device/pma.json",
     "date_field": "decision_date", "sort": "decision_date:desc"},
    {"source_id": "openfda_recall", "name": "FDA 召回",
     "url": "https://api.fda.gov/device/enforcement.json",
     "date_field": "report_date", "sort": "report_date:desc"},
    {"source_id": "openfda_maude", "name": "FDA MAUDE",
     "url": "https://api.fda.gov/device/event.json",
     "date_field": "date_received", "sort": "date_received:desc"},
)


def _upstream_newest(source: dict[str, str], *, timeout: float = 40.0) -> tuple[str | None, str]:
    query = urllib.parse.urlencode({"sort": source["sort"], "limit": 1})
    request = urllib.request.Request(f"{source['url']}?{query}",
                                     headers={"User-Agent": "MedRadar/1.0 (upstream-lag)"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except Exception as error:  # noqa: BLE001 - the number is what we report; the reason is the detail
        return None, f"{type(error).__name__}: {error}"
    results = payload.get("results") or []
    if not results:
        return None, "upstream returned no results"
    value = results[0].get(source["date_field"])
    return (str(value) if value else None), ""


def _ledger_newest(db: str, source_id: str) -> str | None:
    try:
        connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=20)
    except sqlite3.Error:
        return None
    try:
        row = connection.execute(
            "SELECT max(COALESCE(source_published_at, event_date)) FROM intel_event WHERE source_id = ?",
            (source_id,)).fetchone()
    except sqlite3.Error:
        return None
    finally:
        connection.close()
    return str(row[0])[:10] if row and row[0] else None


def _days(a: str | None, b: str | None) -> int | None:
    if not a or not b:
        return None
    try:
        return (date.fromisoformat(a[:10]) - date.fromisoformat(b[:10])).days
    except ValueError:
        return None


def measure(db: str, *, only: str | None = None) -> dict:
    rows = []
    for source in SOURCES:
        if only and source["source_id"] != only:
            continue
        upstream, error = _upstream_newest(source)
        ours = _ledger_newest(db, source["source_id"])
        # Positive means upstream is ahead of us (we are behind), negative means we hold something newer.
        gap = _days(upstream, ours)
        if upstream is None:
            verdict = "UNKNOWN"
        elif gap is None:
            verdict = "UNKNOWN"
        elif abs(gap) <= 1:
            verdict = "SAME"
        elif gap > 0:
            verdict = "BEHIND"
        else:
            verdict = "AHEAD"
        rows.append({"source": source["source_id"], "name": source["name"],
                     "upstream_newest": upstream, "ledger_newest": ours,
                     "upstream_ahead_days": gap, "verdict": verdict, "error": error})
    # UTC with an offset: a naive local stamp reads as UTC downstream and produces a **negative age**
    # (measured 2026-12-11: the ops card and the health check both said "Probe -7.9 h old").
    return {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "rows": rows,
            "behind": [r["source"] for r in rows if r["verdict"] == "BEHIND"]}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--source", default=None)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write", default="",
                        help="把结果写进这个文件，供 /ops 读取（定时器用）")
    args = parser.parse_args(argv)

    report = measure(args.db, only=args.source)
    if args.write:
        # The timer's contract: one JSON file that /ops reads. The page must not make outbound calls while
        # rendering, and a network probe must not be able to slow a page or turn a 500 into a metrics outage.
        from pathlib import Path as _Path

        target = _Path(args.write)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  已写入 {target}")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"上游滞后 · 检查时间 {report['checked_at']}")
    print(f"  {'source':<22}{'upstream newest':>18}{'ledger newest':>16}{'gap(d)':>8}  verdict")
    for row in report["rows"]:
        gap = row["upstream_ahead_days"]
        print(f"  {row['source']:<22}{str(row['upstream_newest']):>18}{str(row['ledger_newest']):>16}"
              f"{(gap if gap is not None else '—'):>8}  {row['verdict']}"
              + (f"   ({row['error'][:40]})" if row["error"] else ""))
    if report["behind"]:
        print(f"\n  我们落后的源：{report['behind']} —— 上游有新记录而我们没有，这才是要修的")
    else:
        print("\n  没有落后的源：上游最新一条我们都有。延迟是**上游发布滞后**，不是我们的抓取。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
