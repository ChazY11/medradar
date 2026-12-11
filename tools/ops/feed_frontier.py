#!/usr/bin/env python3
"""每个 feed 的上游前沿 vs 我们库里的最新：我们落后几天。

为什么需要它（第 314 轮实测）
----------------------------
`events_scan.jsonl` 里 `rss_media` 连续多轮写 `found=0 new=0 upd=0`。
这句话**读不出两件事的区别**：

    上游最近没发新文   → 我们没问题，这个源本来就低频
    我们漏抓了         → 真缺陷，而且账本看起来一模一样

实测三条媒体 feed：上游最新与库里最新**逐条相同**（MPO 2026-10-30、ODT 2026-11-25、
DeviceTalks 2026-11-20）——是第一种。但这个结论每轮手查一次不叫结论，叫运气。

本工具把「落后几天」变成一个数：`落后 = 上游最新发布日 − 库里最新事件日`。
* `0` 天 → 我们追平了；`found=0` 是"上游安静"，不是漏抓
* `>0` 天 → 真的落后，要查扫描器或过滤规则
* 上游取不到 → 打印`说不了`与原因，**不猜**

只读：抓 feed 的头部（与扫描器同一个 `fetch_feed`，所以量的是同一条路），比对库里最新的
`event_date`。不改数据、不写库。
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"


def feeds() -> dict[str, str]:
    """扫描器真正在用的 feed 表。**不另开一份**——两处漂移就量错了对象。"""
    from medradar.intelligence.events.news_rss import FEEDS as LEADS

    out = dict(LEADS)
    try:
        from medradar.intelligence.events import rss_media

        for entry in rss_media.FEEDS:
            source_id = str(entry.get("source_id") or "")
            url = str(entry.get("url") or "")
            if source_id and url:
                out[source_id] = url
    except Exception:  # noqa: BLE001 - 读不到 media 表就只报 leads 那几条
        pass
    return out


def _day(value: str | None) -> date | None:
    text = str(value or "")[:10]
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def newest_stored(db_path: str) -> dict[str, str]:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        rows = conn.execute("SELECT source_id, MAX(event_date) FROM intel_event GROUP BY source_id").fetchall()
    finally:
        conn.close()
    return {str(sid): str(latest or "") for sid, latest in rows}


def semantic_frontier(source_id: str, items: list[dict]) -> tuple[str, str]:
    """车道**真的会写成事件**的条目里最新的那个日期，以及这条车道叫什么。

    第 314 轮实测：`news_mdo` 上游最新是 2026-09-17，而我们库里最新是 2026-09-11，
    看起来落后 6 天。但 09-17 那几条是研究/人事/3D 打印——`lead_events` 一条都不收。
    **原始最新不是这条车道的度量**：leads 车道只写交易类，用原始头比会永远显示"落后"。

    所以每条 feed 用自己的转换器算前沿：
      leads → `news_rss.lead_events(items)` 里最新的 `source_published_at`
      media → `rss_media.is_device_headline()` 为真的条目里最新的发布日期
    两边都退不回去时才用原始最新，并把这一点写进 note。
    """
    from medradar.intelligence.events import news_rss

    try:
        from medradar.intelligence.events.feeds import LANE_OF_SOURCE
    except Exception:  # noqa: BLE001
        LANE_OF_SOURCE = {}
    lane = str(LANE_OF_SOURCE.get(source_id) or "")
    if lane == "leads":
        try:
            events = news_rss.lead_events(items)
            best = max((str(e.source_published_at or "")[:10] for e in events), default="")
            return best, "leads（只收交易类）"
        except Exception:  # noqa: BLE001 - 转换失败就退回原始前沿
            pass
    if lane == "media":
        try:
            from medradar.intelligence.events.rss_media import is_device_headline

            kept = [str(i.get("published") or "")[:10] for i in items
                    if is_device_headline(str(i.get("title") or ""))]
            return max(kept, default=""), "media（只收器械相关）"
        except Exception:  # noqa: BLE001
            pass
    raw = max((str(i.get("published") or "")[:10] for i in items), default="")
    return raw, "原始前沿（车道过滤未计入）"


def measure(db_path: str, *, today: date | None = None) -> list[dict]:
    from medradar.intelligence.events import news_rss

    stored = newest_stored(db_path)
    rows: list[dict] = []
    for source_id, url in sorted(feeds().items()):
        try:
            items = news_rss.fetch_feed(source_id, url, timeout=30)
        except Exception as error:  # noqa: BLE001 - 取不到就说取不到
            rows.append({"source": source_id, "upstream_newest": None, "stored_newest": stored.get(source_id),
                         "behind_days": None, "lane": "?", "note": f"上游取不到：{type(error).__name__}"})
            continue
        try:
            converted = semantic_frontier(source_id, items)
        except Exception:  # noqa: BLE001
            converted = (max((str(i.get("published") or "")[:10] for i in items), default=""),
                         "原始前沿（转换器不可用）")
        upstream, lane_name = converted
        ours = stored.get(source_id) or ""
        up_day, our_day = _day(upstream), _day(ours)
        behind = (up_day - our_day).days if (up_day and our_day) else None
        note = ""
        if behind is None:
            note = "缺少可比日期（我们还没收过这个源，或条目没有 pubDate）"
        elif behind <= 0:
            note = "追平"
        elif behind <= 2:
            note = "差一两天（正常传播时差）"
        else:
            note = "落后：查扫描器或过滤规则"
        rows.append({"source": source_id, "upstream_newest": upstream or None, "stored_newest": ours or None,
                     "behind_days": behind, "lane": lane_name, "note": note})
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    rows = measure(args.db)
    if args.json:
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    print(f"  {'源':<20}{'上游最新':<13}{'库里最新':<13}{'落后天':>7}  车道 · 结论")
    for row in rows:
        behind = "—" if row["behind_days"] is None else str(row["behind_days"])
        print(f"  {row['source']:<20}{str(row['upstream_newest']):<13}{str(row['stored_newest']):<13}{behind:>7}"
              f"  {row['lane']} · {row['note']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
