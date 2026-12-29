#!/usr/bin/env python3
"""Do events pair with observations - and when they do not, is it the key or the coverage?

R128 gave 331 of 342 safety events a record key. This uses those keys to ask what the pairing actually says, and — more
usefully — **why the unpaired ones are unpaired**: a key that does not exist in the other lane is a different defect from a
key space that never overlaps.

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

判据：配对只按「键出现在观测的 `source_record_id` 里」，不做模糊；未配对的再分两类——**该来源在观测里一条都没有**
（覆盖缺口）与**有但键不同**（键空间不同），两者的修法相反。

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
    from tools.ops.event_keys import record_key

    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        events = connection.execute(
            "SELECT event_id, evidence_json, title, source_id FROM intel_event WHERE event_type = ?",
            (event_type,)).fetchall()
        paired: Counter = Counter()
        unpaired: Counter = Counter()
        lane_rows: dict[str, int] = {}
        for event in events:
            source = str(event["source_id"] or "")
            scheme, key = record_key(str(event["evidence_json"] or ""), str(event["title"] or ""), source)
            if not key:
                unpaired["(no key)"] += 1
                continue
            hit = connection.execute(
                "SELECT 1 FROM observation WHERE source_record_id LIKE ? LIMIT 1",
                ("%" + key + "%",)).fetchone()
            if hit:
                paired[scheme] += 1
                continue
            unpaired[scheme] += 1
            lane = LANE.get(source)
            if lane and lane not in lane_rows:
                lane_rows[lane] = connection.execute(
                    "SELECT count(*) FROM observation WHERE source = ?", (lane,)).fetchone()[0]
        return {"event_type": event_type, "events": len(events),
                "paired": dict(paired.most_common()), "paired_total": sum(paired.values()),
                "unpaired": dict(unpaired.most_common()), "unpaired_total": sum(unpaired.values()),
                "lane_rows": lane_rows}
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
    print("  注：只按「键出现在观测的 source_record_id 里」配对，不做模糊匹配。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
