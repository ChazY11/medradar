#!/usr/bin/env python3
"""用基准库量发现率：我们到底发现了"应该发现"的多少。

口径（写死，便于复核）
--------------------
* **发现** = 事件库里存在一条事件，其（canonical 收购方, canonical 标的）与基准条目一致，且事件日期相差 ≤ 60 天；
* **延迟** = 事件的 `source_published_at` 到 `first_detected_at` 的小时数；
* **漏报原因**分三类：`未监测该企业`（该企业不在任何采集名单里）/ `已监测但未抽出`（企业被采集但事件没进库）/
  `基准条目无标的名`（基准本身不完整，不算我们的漏报）；
* dev / holdout 分开报——holdout 是没参与调优的企业，它的数字才是真本事。

用法：
    python tools/ops/baseline_audit.py --baseline data/baseline/events_baseline.jsonl --db /srv/medradar/data/radar/radar.db
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date, datetime, timezone
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.intelligence.events.entity_alias import canonical  # noqa: E402

#: 我们在采的企业（用于区分"没监测"与"监测了但没抽出来"）。与 build_baseline 的独立集不重叠是设计，不是巧合。
MONITORED = {"boston scientific", "medtronic", "johnson & johnson", "stryker", "ge healthcare",
             "philips", "becton dickinson", "abbott", "zimmer biomet", "edwards lifesciences"}


def _load_baseline(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def _load_events(db: str) -> list[dict]:
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=60)
    conn.row_factory = sqlite3.Row
    try:
        rows = [dict(r) for r in conn.execute(
            "SELECT event_id, event_type, title, event_date, source_published_at, first_detected_at,"
            " entities_json, source_id FROM intel_event")]
    finally:
        conn.close()
    for row in rows:
        entities = json.loads(row.get("entities_json") or "[]")
        row["acquirer"] = next((e.get("name") for e in entities if e.get("role") in ("acquirer", "subject", "manufacturer")), "")
        row["target"] = next((e.get("name") for e in entities if e.get("role") == "target"), "")
    return rows


def _hours(published: str | None, detected: str | None) -> float | None:
    """披露到首见的小时数，与 `discovery_latency._hours` 同一口径。

    不截断到 19 个字符：带偏移的值（`2026-12-08T13:14:00+08:00`）那样会丢掉偏移、被读成 UTC，
    正是 `hkex_news` / `news_prnews_health` 那 4 条负时延的成因。naive 值按 UTC。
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


def _day(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def match(baseline: dict, events: list[dict]) -> dict | None:
    company = canonical(baseline.get("company") or "")
    target = canonical(baseline.get("target") or "")
    if not company or not target:
        return None
    base_day = _day(baseline.get("event_date"))
    for event in events:
        if canonical(event.get("acquirer") or "") != company:
            continue
        if canonical(event.get("target") or "") != target:
            continue
        if base_day and _day(event.get("event_date")):
            if abs((_day(event["event_date"]) - base_day).days) > 60:
                continue
        return event
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="baseline_audit")
    parser.add_argument("--baseline", default="data/baseline/events_baseline.jsonl")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    args = parser.parse_args(argv)

    baseline = _load_baseline(Path(args.baseline))
    try:
        events = _load_events(args.db)
    except sqlite3.Error as error:
        print(f"  说不了：读不到事件库（{type(error).__name__}: {error}）")
        return 3

    print(f"  基准 {len(baseline)} 条 · 事件库 {len(events)} 条")
    stats: dict[str, dict[str, int]] = {}
    misses: list[str] = []
    latencies: list[float] = []
    negative: list[tuple[float, dict, dict]] = []

    for row in baseline:
        split = row.get("split") or "holdout"
        bucket = stats.setdefault(split, {"total": 0, "found": 0, "missing": 0})
        bucket["total"] += 1
        hit = match(row, events)
        if hit:
            bucket["found"] += 1
            hours = _hours(hit.get("source_published_at"), hit.get("first_detected_at"))
            # 负时延是时钟不一致（我们先看见、它后被发布），**不是速度**。以前这里把负值钳到 0
            # 再放进中位数：−6h 的 bug 被折成 0h，一次时钟错误就记成"瞬时发现"。
            # 与 `discovery_latency.py` 同一规则：排除在中位数之外，单独列出并印出条数。
            if hours is None:
                pass
            elif hours < 0:
                negative.append((hours, row, hit))
            else:
                latencies.append(hours)
            continue
        bucket["missing"] += 1
        if not row.get("target"):
            why = "基准条目无标的名"
        elif canonical(row.get("company") or "") not in MONITORED:
            why = "未监测该企业"
        else:
            why = "已监测但未抽出"
        misses.append(f"{row.get('company','?')[:24]:<26} → {(row.get('target') or '?')[:32]:<34} [{split}] {why}")

    print("\n  发现率（按来源集合）:")
    for split, bucket in sorted(stats.items()):
        rate = bucket["found"] / bucket["total"] * 100 if bucket["total"] else 0.0
        print(f"    {split:<8} {bucket['found']:>2}/{bucket['total']:<3} = {rate:5.1f}%")

    if latencies:
        ordered = sorted(latencies)
        print(f"\n  发现延迟: 中位 {median(ordered):.1f} 小时 · 最短 {ordered[0]:.1f} · 最长 {ordered[-1]:.1f}"
              f" · 样本 {len(ordered)}")
    else:
        print("\n  发现延迟: 没有可计算的样本（命中事件缺少披露时间或首见时间）")

    if negative:
        print(f"\n  **负时延 {len(negative)} 条**（我们先看见、它后被发布）——时钟不一致，"
              f"已排除在发现延迟的中位数之外：")
        for hours, row, hit in sorted(negative, key=lambda item: item[0])[:20]:
            print(f"    {hours:>7.2f}h  {(row.get('company') or '?')[:24]:<26} → {(row.get('target') or '?')[:30]:<32}"
                  f" 发布 {str(hit.get('source_published_at'))[:19]} 看见 {str(hit.get('first_detected_at'))[:19]}")

    if misses:
        print(f"\n  漏报 {len(misses)} 条（含原因）:")
        for line in misses[:20]:
            print(f"    {line}")
        if len(misses) > 20:
            print(f"    … 另有 {len(misses) - 20} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
