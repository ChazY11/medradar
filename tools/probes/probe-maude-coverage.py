"""MAUDE 覆盖度探针：我们到底扫到哪一年，而不是「最新一条多新」。

为什么需要它（ENG-249 实测）
--------------------------
多轮审计都说「`openfda_maude` 落后上游 20 天」，依据是某个日期字段的最新值。实测后真相不同：

```
maude event_at          max = 2021-04-24   ← 只有一个 2017 年后的记录
maude published_at      max = 2026-06-12
各年 event_at 计数：2015=1320 · 2014=4588 · 2013=3200 · 2012=2664 · 2011=2470 · 2010=2225
上游最新 date_of_event  = 2026-10-31
```

也就是说：**主数据是 2010–2015 的历史块**，2016 年以后几乎为空。
「最新一条有多新」这种单一读数会把这个说成「落后 20 天」——**指标口径又一次把问题说小了**。

这个探针给出三个数，缺一不可：

1. `max(event_at)`：最新一条事件日期；
2. **按年分布**：主数据块在哪一年停住；
3. `max(published_at)`：是否有更新的记录零星进来（有，但不成规模）。

用法：
    python tools/probes/probe-maude-coverage.py --db /srv/medradar/data/radar/radar.db
"""

from __future__ import annotations

import argparse
import sqlite3
import sys

SOURCE = "openfda_maude"


def coverage(db: str) -> dict[str, object]:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        total = connection.execute(
            "SELECT COUNT(*) FROM observation WHERE source = ?", (SOURCE,)).fetchone()[0]
        maximum = connection.execute(
            "SELECT MAX(event_at), MAX(published_at) FROM observation WHERE source = ?",
            (SOURCE,)).fetchone()
        by_year = connection.execute(
            "SELECT substr(event_at, 1, 4) AS y, COUNT(*) FROM observation"
            " WHERE source = ? AND event_at IS NOT NULL AND event_at <> ''"
            " GROUP BY y ORDER BY y DESC LIMIT 12", (SOURCE,)).fetchall()
        recent = connection.execute(
            "SELECT COUNT(*) FROM observation WHERE source = ? AND event_at >= '2026-01-01'",
            (SOURCE,)).fetchone()[0]
    finally:
        connection.close()
    return {"total": total, "max_event_at": maximum[0], "max_published_at": maximum[1],
            "by_year": by_year, "since_2026": recent}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="probe-maude-coverage")
    parser.add_argument("--db", required=True)
    args = parser.parse_args(argv)

    stats = coverage(args.db)
    print(f"  {SOURCE} 总数            {stats['total']:,}")
    print(f"  max(event_at)          {stats['max_event_at']}")
    print(f"  max(published_at)      {stats['max_published_at']}")
    print(f"  2026 年以后的事件       {stats['since_2026']:,}    ← 主数据是否真的在跟")
    print("  按年分布（最近 12 年）:")
    for year, count in stats["by_year"]:
        print(f"    {year}  {count:>6,}")
    print()
    print("  读法：如果「按年分布」在某一年突然停止，说明**回填没扫到近年**，")
    print("  而不是「上游没有新事件」。只看 max(event_at) 会把这件事说成「落后几天」。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
