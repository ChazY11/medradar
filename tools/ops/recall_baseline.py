#!/usr/bin/env python3
"""漏报基准 v0：拿 10 条**外部已知**的行业事件，问一个只能回答「有/没有」的问题。

**它不测准确率，只测发现。** 每条事件先用 company 与 product 两组词在库里找，命中就记下最早一条的
`first_observed_at` 与事件日期之差；没命中就是「未发现」。**未发现不是错误**——它是一条关于覆盖面的陈述，
而且是这个产品最该被量的一条：如果外面的世界发生的事我们看不见，那么页面多漂亮都没用。

**样本本身是 C 级证据。** `RECALL_BASELINE_V0.json` 里的日期与表述由本会话凭公开知识整理，
**没有逐条核一手公告**。所以：
  · 「我们发现了吗」——A 级（可直接查库复现）；
  · 「这件事确实发生在那个日期」——C 级（待核）。
两者不能混着引用。任何一条要写进对外材料前，先核一手来源。

只读。用法：

    python tools/ops/recall_baseline.py --baseline docs/radar/RECALL_BASELINE_V0.json
    python tools/ops/recall_baseline.py --baseline … --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"
DEFAULT_BASELINE = "/srv/medradar/radar/app/docs/radar/RECALL_BASELINE_V0.json"

#: How close the world's own date has to be before a hit counts as **this** event.
#: EVOLUTION-002 R20 measured the difference this threshold makes: keyword coverage 8/10, same event 1/10.
SAME_EVENT_DAYS = 90


def _ro(db: str) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def _moment(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(timezone.utc)


def _matched(title: str, company_any: list[str], product_any: list[str]) -> bool:
    lowered = (title or "").lower()
    company = any(word.lower() in lowered for word in company_any)
    product = any(word.lower() in lowered for word in product_any)
    return company and product


def search(connection: sqlite3.Connection, event: dict, window_before: int, window_after: int) -> dict:
    """Was it ever seen, when did the world say it happened, and how late did we see it.

    Corpus-wide match, because `first_observed_at` is our ingestion clock: a backfilled 2021 recall has a 2021
    `event_at` and a 2026 `first_observed_at`, so filtering by a window around 2021 would exclude it by
    construction (measured: 0 of 10 that way, which was a fact about the query).
    """
    date = _moment(event["date"] + "T00:00:00Z")
    rows = connection.execute(
        "SELECT observation_id, source, title, first_observed_at, event_at, published_at"
        " FROM observation ORDER BY first_observed_at LIMIT 400000").fetchall()
    hits = [dict(row) for row in rows
            if _matched(row["title"], event["company_any"], event["product_any"])]

    events = connection.execute(
        "SELECT event_id, event_type, title, first_detected_at, event_date"
        " FROM intel_event ORDER BY first_detected_at LIMIT 400000").fetchall()
    event_hits = [dict(row) for row in events
                  if _matched(row["title"], event["company_any"], event["product_any"])]

    candidates: list[dict] = []
    for hit in hits:
        candidates.append({"kind": "observation", "source": hit["source"], "title": hit["title"][:120],
                           "seen_at": hit["first_observed_at"], "id": hit["observation_id"],
                           "world_date": hit.get("event_at") or hit.get("published_at")})
    for hit in event_hits:
        candidates.append({"kind": "event", "source": hit["event_type"], "title": hit["title"][:120],
                           "seen_at": hit["first_detected_at"], "id": hit["event_id"],
                           "world_date": hit.get("event_date")})

    if not candidates:
        return {"id": event["id"], "found": False,
                "reason": "no observation or event title matched company ∩ product anywhere in the corpus"}

    def _world(item: dict) -> datetime | None:
        """The world's own date for a candidate, or None when the row carries no usable one."""
        if not item.get("world_date"):
            return None
        try:
            return _moment(item["world_date"])
        except (TypeError, ValueError):
            return None

    def _rank(item: dict) -> tuple[int, float]:
        """A candidate the world dates outranks one it does not.

        An undated row used to borrow the baseline's own date and score distance **0**, so it beat every dated
        row: the event was reported "world date not verified" while a dated match for the same event sat further
        down the same list. Nearest dated row first; undated rows only when nothing is dated.
        """
        world = _world(item)
        if world is None:
            return (1, 0.0)
        return (0, abs((world - date).total_seconds()))

    best = min(candidates, key=_rank)
    world = _world(best)
    same_event = world is not None and abs((world - date).total_seconds()) <= SAME_EVENT_DAYS * 86400
    latency = (_moment(best["seen_at"]) - date).total_seconds() / 86400
    return {"id": event["id"], "found": True, "best": best,
            "latency_days": round(latency, 1),
            "observations": len(hits), "events": len(event_hits),
            "same_event": same_event,
            "date_agrees_with_world": same_event}


def run(db: str, baseline_path: str) -> dict:
    baseline = json.loads(Path(baseline_path).read_text(encoding="utf-8"))
    rule = baseline.get("match_rule") or {}
    before = int(rule.get("window_before_days") or 90)
    after = int(rule.get("window_after_days") or 540)
    connection = _ro(db)
    try:
        results = [search(connection, event, before, after) for event in baseline["events"]]
    finally:
        connection.close()
    found = [item for item in results if item["found"]]
    same_event = [item for item in results if item.get("same_event")]
    total = len(results)
    return {"baseline": baseline_path, "window": {"before_days": before, "after_days": after},
            "events": total, "found": len(found), "missed": total - len(found),
            "same_event": len(same_event),
            # Two different questions with two different answers (R20: 8/10 vs 1/10). Both are printed, and the
            # one the founder measures is `discovery_rate` - never `keyword_coverage`.
            "keyword_coverage": round(len(found) / total, 3) if total else None,
            "discovery_rate": round(len(same_event) / total, 3) if total else None,
            "results": results}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--baseline", default=DEFAULT_BASELINE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = run(args.db, args.baseline)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    print(f"漏报基准 v0 · {report['events']} 条外部已知事件 · "
          f"窗口 -{report['window']['before_days']}d..+{report['window']['after_days']}d")
    print(f"同事件发现 {report['same_event']}/{report['events']} ({(report['discovery_rate'] or 0) * 100:.1f}%)"
          f"   ← 发现率：世界日期与样本日期相差 ≤{SAME_EVENT_DAYS} 天")
    print(f"关键词覆盖 {report['found']}/{report['events']} ({(report['keyword_coverage'] or 0) * 100:.1f}%)"
          f"   ← 只是「同公司 ∩ 同产品」出现在标题里，**不是**发现了同一件事")
    print(f"未发现 {report['missed']}")
    for item in report["results"]:
        if item["found"]:
            best = item["best"]
            if item.get("same_event"):
                agrees = "同一件事"
            elif best.get("world_date"):
                agrees = "另一件事"
            else:
                agrees = "世界日期未核"
            world = (best.get("world_date") or "—")[:10]
            print(f"  ✓ {item['id']:<26} {best['kind']:<11} {best['source']:<20} "
                  f"世界日期 {world:<10} 时延 {item['latency_days']:>8.1f} 天 · {agrees} · {best['title'][:36]}")
        else:
            print(f"  ✗ {item['id']:<26} 未发现")
    print("\n「未发现」是覆盖面的陈述，不是错误；要把它变成漏报率，需要逐条核一手来源并配人工标注。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
