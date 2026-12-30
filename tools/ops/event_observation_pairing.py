#!/usr/bin/env python3
"""Do events pair with observations - and when they do not, is it the key or the coverage?

R128 gave 331 of 342 safety events a record key. This tool answers what the pairing actually says, and — more
usefully — **which source lanes hold the remaining gaps**. It is the command-line counterpart of the `/ops`
evidence-reconciliation block and deliberately uses the same extractors and matching rules as that page.

实测 2026-12-13：

```
safety_event 342 条 · 有键 331 · 无键 11
  已配对 MHRA 26 · FDA 132 · MAUDE 1  = 159
  未配对 BfArM 24 · MHRA 16 · MAUDE 129 · HealthCanada 3 · 无键 11  = 183

openfda_maude 观测 34,722 条，official_identifier 位数 3–8（样本 131 · 4359620 · 51422329）
事件 mdr_report_key 129 个，**全部 8 位**（50086458 …）· 与观测交集 1
```

**所以 MAUDE 的 129 条不是「键写错了」，是两批次覆盖的年代不同**：观测是从老记录开始铺的（3–5 位键），
事件是 2026 年的新报告（8 位键）。**同一个来源、同一个字段、不同的时间带。**

判据：编号按来源自身写法解析并**精确**匹配 `source_record_id`；编号落空时，再按去掉 query/fragment
后的证据 URL 匹配 `observation.source_url`。后者是必要的：不少来源在观测侧使用内部数字/UUID，事件只有 URL。
未配对的仍保留来源与对应观测车道行数，用于区分采集缺口与键空间问题。

用法：
    python tools/ops/event_observation_pairing.py
    python tools/ops/event_observation_pairing.py --event-type safety_event --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"

#: Event source → the observation source that should hold the same records.
LANE = {
    "openfda_maude": "openfda_maude",
    "openfda_recall": "openfda_recall",
    "openfda_510k": "openfda_device",
    "openfda_pma": "openfda_pma",
    "mhra_fsn": "mhra_fsn",
    "mhra_alerts": "mhra_alerts",
    "bfarm_fsn": "bfarm_fsn",
    "health_canada": "health_canada",
    "fda_device_alerts": "fda_device_alerts",
    "ansm_alerts": "ansm_alerts",
    "medwatch_alerts": "medwatch_alerts",
}


def pairing(radar: str = DEFAULT_RADAR, *, event_type: str = "safety_event") -> dict:
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[2]))
    # These are the exact helpers used by `_backing_block` on `/ops`.  Keeping one
    # implementation is deliberate: the old CLI used its own broad substring
    # lookup, had no URL fallback, and reported 978/317 while production showed
    # 1094/201 (now 1096/199 after the URL-pool truncation fix in PR2343).
    from medradar.radar.pages import _event_keys, _evidence_urls, _observation_ids, _plain_url

    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        events = connection.execute(
            "SELECT event_id, evidence_json, title, source_id FROM intel_event WHERE event_type = ?",
            (event_type,)).fetchall()
        paired: Counter = Counter()
        unpaired: Counter = Counter()
        wanted: set[str] = set()
        keys: list[tuple[str, str] | None] = []
        urls_per_event: list[list[str]] = []
        url_pool: list[str] = []
        for event in events:
            source = str(event["source_id"] or "")
            evidence = str(event["evidence_json"] or "")
            head, value = _event_keys(evidence, str(event["title"] or ""), source)
            if head and value:
                wanted.update(_observation_ids(value, head))
                keys.append((head, value))
            else:
                keys.append(None)
            found_urls = _evidence_urls(evidence)
            urls_per_event.append(found_urls)
            url_pool.extend(found_urls)

        found_ids: set[str] = set()
        if wanted:
            placeholders = ",".join("?" for _ in wanted)
            for (record,) in connection.execute(
                    f"SELECT source_record_id FROM observation WHERE source_record_id IN ({placeholders})",
                    tuple(wanted)):
                found_ids.add(str(record))

        found_urls: set[str] = set()
        pool = list(dict.fromkeys(url_pool))
        if pool:
            try:
                # Same bounded batches as the page: 128 bases * two predicates =
                # 256 parameters, below legacy SQLite's 999-parameter limit.
                for start in range(0, len(pool), 128):
                    chunk = pool[start:start + 128]
                    conditions = " OR ".join(["source_url = ?", "source_url LIKE ?"] * len(chunk))
                    params: list[str] = []
                    for candidate in chunk:
                        params.extend([candidate, candidate + "#%"])
                    for (record,) in connection.execute(
                            f"SELECT source_url FROM observation WHERE {conditions}", tuple(params)):
                        found_urls.add(_plain_url(str(record)))
            except sqlite3.Error:
                # Older ledgers may lack source_url.  Match the page's fallback
                # to exact-ID pairing rather than hiding the whole result.
                found_urls = set()

        paired_by_method: Counter = Counter()
        unpaired_unkeyed = 0
        lane_rows: dict[str, int] = {}
        for index, event in enumerate(events):
            source = str(event["source_id"] or "")
            key = keys[index]
            by_id = bool(key) and any(candidate in found_ids for candidate in _observation_ids(key[1], key[0]))
            by_url = any(candidate in found_urls for candidate in urls_per_event[index])
            label = source or "未知来源"
            if by_id or by_url:
                paired[label] += 1
                paired_by_method["both" if by_id and by_url else "id_only" if by_id else "url_only"] += 1
            else:
                unpaired[label] += 1
                if key is None:
                    unpaired_unkeyed += 1
                lane = LANE.get(source)
                if lane and lane not in lane_rows:
                    lane_rows[lane] = connection.execute(
                        "SELECT count(*) FROM observation WHERE source = ?", (lane,)).fetchone()[0]
        return {
            "event_type": event_type, "events": len(events),
            "paired": dict(paired.most_common()), "paired_total": sum(paired.values()),
            "unpaired": dict(unpaired.most_common()), "unpaired_total": sum(unpaired.values()),
            "unpaired_unkeyed": unpaired_unkeyed,
            "paired_by_method": {name: paired_by_method.get(name, 0) for name in ("id_only", "url_only", "both")},
            "keyed_events": sum(item is not None for item in keys),
            "unkeyed_events": sum(item is None for item in keys),
            "lane_rows": lane_rows,
        }
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--event-type", default="safety_event")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = pairing(args.radar, event_type=args.event_type)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"{data['event_type']} · {data['events']} 条 · 已配对 {data['paired_total']} · 未配对 {data['unpaired_total']}")
    print(f"  已配对: {data['paired']}")
    print(f"  未配对: {data['unpaired']}")
    if data["lane_rows"]:
        print(f"  未配对来源对应的观测车道现有行数: {data['lane_rows']}")
        print("   → 车道有行却配不上 = 键空间/时间带不同；车道零行 = 覆盖缺口")
    print("  注：编号按来源自身写法精确匹配；编号落空时按证据 URL 与观测 source_url 匹配。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
