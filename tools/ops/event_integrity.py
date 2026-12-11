#!/usr/bin/env python3
"""事件完整性：标题说的是谁，实体说的是谁。

**为什么有这条检查。** 2026-12-11 在 R26 里查「跨源边」时撞见两条事件，标题是
`UNIVERSITY OF PITTSBURGH … 获 National Institute on Drug Abuse 资助`，实体却是 `AxoGen`；
另一条标题 `Tactile Systems · 8-K item 2.02`，实体是 `Medtronic plc`。

这说明库里有**标题与实体互相矛盾的记录**——它们的 `event_id` 由（类型, 日期, 参与方）导出，而某些工具
（`backfill_counterparty.py` 的 `UPDATE … SET entities_json=?, extra_json=?, title=?`、
`recompute_event_ids.py` 的重算）就地改过实体，于是「id 说这是一件事，标题说的是另一件」。

这种行不能被当成正常事件：它会把公司对比、跨源关联、召回率基准全部算脏。所以先量出来、编号列清楚，
再由 health 每次都量——**没有度量的坏数据等于没发现**。

判据（刻意保守，避免把 `BOSTON SCIENTIFIC CORP` vs `Boston Scientific` 这类后缀差异当错误）：
去掉 corp/inc/ltd/plc 等噪声词后，实体的主体（role=subject）至少有一个在标题里覆盖 ≥60% 的词。
覆盖不到就是「标题没说是谁」。

只读。用法：

    python tools/ops/event_integrity.py
    python tools/ops/event_integrity.py --json
    python tools/ops/event_integrity.py --source sec_edgar --limit 10
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: 判据只有一份，在写入路径上也用同一份：audit 与 store.upsert 若各写一套，读的时候说没事、写的时候拒掉，
#: 或者反过来，都是最难查的那类 bug。
from medradar.intelligence.events.integrity import (  # noqa: E402
    COVERAGE, NOISE, title_names_a_subject, tokens)


def audit(db: str, *, source: str | None = None, limit: int = 0) -> dict:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        sql = ("SELECT event_id, source_id, event_type, title, entities_json, extra_json,"
               " first_detected_at, updated_at FROM intel_event")
        params: tuple = ()
        if source:
            sql += " WHERE source_id = ?"
            params = (source,)
        if limit:
            sql += " LIMIT ?"
            params = params + (int(limit),)
        rows = connection.execute(sql, params).fetchall()
    finally:
        connection.close()

    mismatched = []
    for row in rows:
        try:
            entities = json.loads(row["entities_json"] or "[]")
        except (TypeError, ValueError):
            continue
        if not isinstance(entities, list):
            continue
        if title_names_a_subject(row["title"], entities):
            continue
        subjects = [item.get("name") for item in entities
                    if isinstance(item, dict) and item.get("role") == "subject"]
        try:
            extra_keys = sorted(json.loads(row["extra_json"] or "{}"))
        except (TypeError, ValueError):
            extra_keys = []
        mismatched.append({
            "event_id": row["event_id"], "source": row["source_id"], "type": row["event_type"],
            "title": (row["title"] or "")[:90], "subjects": subjects[:3],
            "first_detected_at": row["first_detected_at"], "updated_at": row["updated_at"],
            "extra_keys": extra_keys[:6],
        })

    by_source = Counter(item["source"] for item in mismatched)
    return {"events": len(rows), "mismatched": len(mismatched),
            "share": round(len(mismatched) / len(rows), 4) if rows else 0.0,
            "by_source": dict(by_source.most_common()),
            "items": mismatched}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--source", default=None)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = audit(args.db, source=args.source, limit=args.limit)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"事件完整性 · {report['events']:,} 条事件 · 标题没说到实体主体的 "
          f"{report['mismatched']:,} 条 ({report['share']:.1%})")
    if report["by_source"]:
        print("  按来源:", report["by_source"])
    for item in report["items"]:
        print(f"  {item['event_id']} {item['source']:<22} 主体={item['subjects']}")
        print(f"     标题: {item['title']}")
        print(f"     extra: {item['extra_keys']} · 首见 {item['first_detected_at'][:19]} · "
              f"改于 {str(item['updated_at'])[:19]}")
    if report["mismatched"]:
        print("\n这些行的标题与实体互相矛盾：event_id 由（类型·日期·参与方）导出，实体被就地改过之后，"
              "标题仍来自原始记录。它们不能当作正常事件用于统计。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
