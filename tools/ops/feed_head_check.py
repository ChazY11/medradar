#!/usr/bin/env python3
"""Compare each news feed's **own** newest item with what we stored.

**比较必须与自己的过滤条件对齐（R50）。** 第一版把「上游最新一条」当成基准，于是 `news_medtechdive` 永远显示
BEHIND——实测 2026-12-11：feed 有 10 条（最新 12-10），而 `lead_events` 对它们产出 **0 条**：这是一条**交易线索**
车道（收购/授权/上市），不是综合新闻车道。拿「综合新闻的最新一条」要求一条只产交易线索的车道，是一个永久的假警报。
所以上游头部改按**同一把尺**计算：只取那些真的会被写成事件的条目（`lead_events` 跑一遍）。原始头部另外记在
`raw_head_hours` 里，用来说明「上游发了 10 条、其中 0 条符合我们的过滤」。

**为什么必须问上游，而不是继续调判据。** 2026-12-11 的核对覆盖率把四个新闻源判成「头部陈旧」。再往前一轮我刚
收紧过判据（R48），但判据只能决定「我们有没有在跑」；**它永远回答不了「上游到底有没有新东西」**。这三个问题需要
三种处理，只有问过上游才分得开：

    BEHIND        上游有比我们更新的条目     -> 我们在漏，去查扫描/过滤
    LEVEL         上游最新 == 我们最新       -> 正常
    （另一条正交事实）上游头部自己有多旧，写在 `feed_age_hours` 里，不并进判定
    NO-ADAPTER    配置里没有这个源的 feed    -> 孤儿源：没人生产它，谈不上陈旧

实测（2026-12-11，当时四个源都报「头部陈旧」）：

    news_medtechdive  上游最新 2026-12-10T15:29  我们最新 2026-12-07  -> BEHIND（差 3 天）
    news_mdo          上游最新 2026-09-17        我们最新 2026-09-11  -> FEED-QUIET（feed 自己停了 3 个月）
    news_prnews_health 上游最新 2026-12-11T02:19 我们最新 2026-12-10  -> BEHIND（差 1 天）
    news_medcity      配置里没有 feed                                -> NO-ADAPTER

也就是说**四个「陈旧」里，只有两个是我们在漏**；`news_mdo` 是上游安静，`news_medcity` 根本没有生产它的适配器。
一个指标把三种事实塞进同一个标签，读者就只能去猜。

只读（只发一次 GET）。用法：

    python tools/ops/feed_head_check.py
    python tools/ops/feed_head_check.py --json
    python tools/ops/feed_head_check.py --behind-hours 24
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from datetime import datetime, timezone

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: 上游比我们新这么多小时才算「我们在漏」。新闻稿有编辑与分发延迟，一天以内不算问题。
BEHIND_HOURS = 24.0


def _moment(value: object) -> datetime | None:
    if not value:
        return None
    text = str(value).strip()
    try:
        moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        # RSS 里还有 `Sun, 07 Dec 2026 10:19:00 +0000` 这种格式
        try:
            from email.utils import parsedate_to_datetime

            moment = parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def newest_stored(db: str) -> dict[str, datetime | None]:
    """The newest publication time we hold per source - the head, not the tail."""
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        out: dict[str, datetime | None] = {}
        for row in connection.execute(
                "SELECT source_id, MAX(COALESCE(source_published_at, event_date)) AS newest"
                " FROM intel_event GROUP BY 1"):
            out[str(row["source_id"])] = _moment(row["newest"])
        return out
    finally:
        connection.close()


#: 每条 feed 属于哪条车道。**尺子必须跟着车道走**：
#: `leads` 车道（`news_rss.lead_events`）只把交易类标题写成事件，所以它的上游头部只能算「符合交易过滤的条目」；
#: `media` 车道（`rss_media`）按器械相关性收录条目，绝大多数条目都会入库，所以它的上游头部就是原始头部。
#: 用同一把尺量两条车道，就会把一条在工作的车道报成「过滤条件对不上」——R50 第一版正是如此：三个 media 源
#: （devicetalks/mpo/odt）与上游 0.0 小时完全对齐，却被判成 NO-MATCHING-ITEMS。
LANE_OF_SOURCE: dict[str, str] = {
    "news_prnews_health": "leads",
    "news_mdo": "leads",
    "news_medtechdive": "leads",
    "news_devicetalks": "media",
    "news_mpo": "media",
    "news_odt": "media",
    "news_medcity": "media",
}


def all_feeds() -> dict[str, str]:
    """Every configured feed, from **both** registries.

    Round 755 (R49). The first version read only `news_rss.FEEDS` (three feeds) and reported four sources as
    "orphans with no adapter" - `news_devicetalks`, `news_mpo`, `news_odt`, `news_medcity`. They are produced by the
    `rss_media` scanner, which keeps its own registry. Declaring four working feeds unwatched would have been the
    exact error this round exists to prevent: a verdict about the wrong subject.
    """
    from medradar.intelligence.events.news_rss import FEEDS as LEADS
    from medradar.intelligence.events.rss_media import FEEDS as MEDIA

    feeds = dict(LEADS)
    for entry in MEDIA:
        source_id = str(entry.get("source_id") or "")
        url = str(entry.get("url") or "")
        if source_id and url:
            feeds[source_id] = url
    return feeds


def check(db: str, *, behind_hours: float = BEHIND_HOURS,
          feeds: dict[str, str] | None = None) -> dict:
    from medradar.intelligence.events.news_rss import fetch_feed

    feeds = dict(feeds if feeds is not None else all_feeds())
    stored = newest_stored(db)
    now = datetime.now(timezone.utc)
    rows = []
    for source, url in sorted(feeds.items()):
        try:
            items = fetch_feed(source, url)
        except Exception as error:  # noqa: BLE001 - a reachability problem is a result, not a crash
            rows.append({"source": source, "verdict": "UNREACHABLE",
                         "upstream_newest": None, "stored_newest": None,
                         "behind_hours": None, "note": type(error).__name__})
            continue
        from medradar.intelligence.events.news_rss import lead_events

        stamps = [_moment(item.get("published") or item.get("published_at")) for item in items]
        raw_upstream = max((stamp for stamp in stamps if stamp), default=None)
        # 同一把尺：只算真的会被写成事件的条目。
        lane = LANE_OF_SOURCE.get(source, "leads")
        if lane == "media":
            # media 车道按器械相关性收录，几乎所有条目都会入库：原始头部就是它的上游头部。
            matched = items
            filtered_upstream = raw_upstream
        else:
            try:
                matched = lead_events(items)
            except Exception:  # noqa: BLE001 - a parse problem must not turn into a verdict
                matched = []
            # **用披露时刻，不用 `event_date`**。实测 2026-12-11：`news_mdo` 的 feed 有精确到秒的 pubDate
            # （18:15:17+00:00），而我们的事件 `event_date` 是 `day` 精度——按 `event_date` 算，上游头部会
            # 显示成 `2026-09-11T00:00:00`，看着像「只有日期」，其实是**我自己读错了字段**。
            # 这与 R40 修精度标签、R45 修 `updated_at` 是同一个毛病：把「我们的记账字段」当成「事实时间」。
            stamps_of_matches = [
                _moment(event.source_published_at or event.event_date) for event in matched]
            filtered_upstream = max((stamp for stamp in stamps_of_matches if stamp), default=None)
        # 匹配到条目时用过滤后的头部；一条都没匹配时 `NO-MATCHING-ITEMS` 已在判定里截住，
        # 这里仍回落到原始头部，好让 `raw_head_hours` 有一个可比的数。
        upstream = filtered_upstream if matched else raw_upstream
        ours = stored.get(source)
        behind = None
        if upstream and ours:
            behind = round((upstream - ours).total_seconds() / 3600, 1)
        if not items:
            verdict = "EMPTY-FEED"
        elif not matched and items:
            # 上游有稿子，但没有一条符合本车道的过滤条件。这不是「我们在漏」，也不是「上游安静」，
            # 而是**两边对不上**——要让读者看见，而不是混进 BEHIND。
            # 只在 `leads` 车道可能出现：`media` 车道的「匹配」就是收录本身。
            verdict = "NO-MATCHING-ITEMS"
        elif upstream is None:
            verdict = "NO-DATES"
        elif ours is None:
            verdict = "NEVER-STORED"
        elif behind is not None and behind > behind_hours:
            verdict = "BEHIND"
        elif behind is not None and behind < -behind_hours:
            # 我们比上游还新：多半是时区或解析把日期放错了位置，值得看一眼
            verdict = "WE-AHEAD"
        else:
            verdict = "LEVEL"
        feed_age = (round((now - upstream).total_seconds() / 3600, 1)
                    if upstream is not None else None)
        # **午夜的两种来源必须分开**。实测 2026-12-11：`news_prnews_health` 的原始 pubDate 里就有
        # `Fri, 11 Dec 2026 00:00:00 +0000`——那是**feed 自己只给日期**；而 `news_mdo` 的午夜是我读错字段
        # 造成的。同一个 `T00:00:00`，一个要照实标注，一个要修工具，混在一起就永远分不清。
        head_precision = ("day" if (upstream is not None and upstream.hour == 0 and upstream.minute == 0
                                    and upstream.second == 0) else "exact")
        rows.append({"source": source, "verdict": verdict,
                     "upstream_newest": upstream.isoformat(timespec="seconds") if upstream else None,
                     "stored_newest": ours.isoformat(timespec="seconds") if ours else None,
                     "behind_hours": behind,
                     # **两个正交的事实**：我们落后多少（behind_hours），以及上游自己的头部有多旧
                     # （feed_age_hours）。前者决定该不该修我们的扫描，后者解释为什么这个数值小也只是
                     # 「一条三个月前的稿子」。混成一个「陈旧」标签，读者就只能猜。
                     "feed_age_hours": feed_age,
                     "head_precision": head_precision,
                     "items": len(items),
                     "lane": lane,
                     "matched": len(matched),
                     "raw_head_hours": (round((now - raw_upstream).total_seconds() / 3600, 1)
                                        if raw_upstream is not None else None)})
    from medradar.intelligence.events.retired import RETIRED_SOURCES, is_retired

    known = {row["source"] for row in rows}
    unseen = sorted(source for source in stored
                    if source.startswith("news_") and source not in known)
    # 退役的源不是孤儿：它有历史事件、没有适配器，而且那是**有证据的决定**。
    orphans = [source for source in unseen if not is_retired(source)]
    retired = [source for source in unseen if is_retired(source)]
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "behind_hours": float(behind_hours),
        "behind": [row["source"] for row in rows if row["verdict"] == "BEHIND"],
        "feed_quiet": [row["source"] for row in rows if row["verdict"] == "LEVEL"
                       and row["upstream_newest"] and row["behind_hours"] is not None
                       and row["behind_hours"] > -behind_hours],
        "unreachable": [row["source"] for row in rows if row["verdict"] == "UNREACHABLE"],
        "orphans": orphans,
        "retired": retired,
        "retired_notes": {source: RETIRED_SOURCES[source] for source in retired},
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--behind-hours", type=float, default=BEHIND_HOURS)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = check(args.db, behind_hours=args.behind_hours)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"新闻源头部核对 · {report['checked_at']} · 上游比我们新 {report['behind_hours']:.0f}h 以上才算「在漏」")
    print(f"  {'source':<22}{'上游最新':>22}{'我们最新':>22}{'差(h)':>9}{'上游年龄':>7}  lane   verdict")
    for row in report["rows"]:
        upstream = (row["upstream_newest"] or "—")[:19]
        ours = (row["stored_newest"] or "—")[:19]
        behind = "—" if row["behind_hours"] is None else f"{row['behind_hours']:.1f}"
        age = "—" if row.get("feed_age_hours") is None else f"{row['feed_age_hours'] / 24:.0f}d"
        print(f"  {row['source'][:21]:<22}{upstream:>22}{ours:>22}{behind:>9}{age:>7}  "
              f"{row.get('lane', '—'):<6} {row['verdict']}")
    unmatched = [row["source"] for row in report["rows"] if row["verdict"] == "NO-MATCHING-ITEMS"]
    if unmatched:
        print(f"\n  **过滤条件对不上**：{unmatched}——上游有稿子，但没有一条符合本车道的过滤条件；"
              f"这是两边不匹配，不是我们在漏，也不是上游安静。")
    coarse = [row["source"] for row in report["rows"] if row.get("head_precision") == "day"]
    if coarse:
        print(f"  feed 只给到日（头部恰好是 00:00:00，按 feed 自己的精度标注）：{coarse}")
    if report["behind"]:
        print(f"  **我们在漏**：{report['behind']}——上游有符合条件且比我们更新的条目，去查扫描窗口与写入。")
    if report["orphans"]:
        print(f"  孤儿源（有历史事件、配置里没有 feed，没人生产它）：{report['orphans']}")
    if report.get("retired"):
        for source in report["retired"]:
            note = report["retired_notes"][source]
            print(f"  已退役：{source} — {note['reason']}（{note['retired_on']}）；证据：{note['evidence'][:60]}…")
            print(f"            {note['kept']}")
    if report["unreachable"]:
        print(f"  取不到（HTTP 失败/超时）：{report['unreachable']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
