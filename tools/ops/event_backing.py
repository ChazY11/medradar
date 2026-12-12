#!/usr/bin/env python3
"""Do the events stand on observations - or on nothing we can audit?

R118 found 820 approval events whose records never appeared in `admission_current` and left the reason open. This asks one
level lower: **is there an observation underneath the event at all?**

实测 2026-12-12：

```
批准事件 606 条（openfda_510k 326 · openfda_pma 221 · cninfo_announcements 59）
  有底层观测 155 · 没有 387
  没有的事件按来源：openfda_510k 314 · openfda_pma 73
```

**387 条批准事件在我们的事件库里，但它们引用的编号在 `observation` 里一条都没有。** 这意味着：没有底层观测、
就没有准入判定、也没有可复核的证据行——**事件比它的证据活得长**。

这不是「准入漏跑」，是**两条车道各有各的来源**：事件由公告/清关抓取生成，观测由增量同步生成，两者没有互相校验。

判据：编号只在 `source_record_id` 上做**完全包含匹配**，不做厂商名或日期匹配；找不到就计入「没有」，不推测。

用法：
    python tools/ops/event_backing.py
    python tools/ops/event_backing.py --event-type safety_event --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
RECORD = re.compile(r"([PKZ]-?\d{4,7}(?:-\d{4})?)")


def first_record(*texts: str) -> str | None:
    for text in texts:
        match = RECORD.search(text or "")
        if match:
            return match.group(1).upper()
    return None


def canonical_ids(record: str) -> list[str]:
    """同一个编号在库里的几种规范写法。

    **R123 的要点**：R122 用「编号出现在 source_record_id 里」来判有没有底层观测，得到的 314 条缺失是真的——
    但那次比较没有把规范写法写出来。观测用的是 510k:K760971 / pma:P970004，事件用的是裸 K760971；
    先把候选写法穷举，找不到 才等于「真缺失」，而不是「写法没对上」。
    """
    key = (record or "").strip().upper()
    if not key:
        return []
    head = key[0]
    prefix = "510k:" if head == "K" else ("pma:" if head == "P" else "recall:")
    return [prefix + key, key]


def supplement_prefixes(record: str) -> list[str]:
    """PMA 的补编写法。

    **R124 的要点**：openfda_pma 的观测存的是 pma:P940015:S052——补编用**冒号**追加，基准号不是完整 id。
    R123 的精确匹配对 510(k) 是对的（那边一条观测都没有），对 PMA 就太严：pma:P970004 永远匹配不到
    pma:P970004:S458。所以 PMA 需要按前缀找，**这不是放宽判据，是认清编号的实际写法**。
    """
    key = (record or "").strip().upper()
    if not key.startswith("P") or len(key) < 7:
        return []
    return ["pma:" + key + ":"]


def audit(radar: str = DEFAULT_RADAR, *, event_type: str = "regulatory_approval") -> dict:
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        events = connection.execute(
            "SELECT event_id, title, evidence_json, source_id FROM intel_event WHERE event_type = ?",
            (event_type,)).fetchall()
        backed = unbacked = unlabelled = 0
        by_source: Counter = Counter()
        samples = []
        for event in events:
            key = first_record(str(event["evidence_json"] or ""), str(event["title"] or ""))
            if key is None:
                unlabelled += 1
                continue
            found = None
            for candidate in canonical_ids(key):
                found = connection.execute(
                    "SELECT o.observation_id, a.decision FROM observation o"
                    " LEFT JOIN admission_current a ON a.observation_id = o.observation_id"
                    " WHERE upper(o.source_record_id) = ? LIMIT 1", (candidate.upper(),)).fetchone()
                if found:
                    break
            if not found:
                for prefix in supplement_prefixes(key):
                    found = connection.execute(
                        "SELECT o.observation_id, a.decision FROM observation o"
                        " LEFT JOIN admission_current a ON a.observation_id = o.observation_id"
                        " WHERE upper(o.source_record_id) LIKE ? LIMIT 1", (prefix.upper() + "%",)).fetchone()
                    if found:
                        break
            if found:
                backed += 1
            else:
                unbacked += 1
                by_source[str(event["source_id"])] += 1
                if len(samples) < 6:
                    samples.append({"event": str(event["event_id"]), "record": key,
                                    "source": str(event["source_id"]),
                                    "title": str(event["title"] or "")[:70]})
    finally:
        connection.close()
    return {"event_type": event_type, "events": len(events), "backed": backed,
            "unbacked": unbacked, "unlabelled": unlabelled,
            "unbacked_by_source": dict(by_source.most_common()), "samples": samples}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--event-type", default="regulatory_approval")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = audit(args.radar, event_type=args.event_type)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"{data['event_type']} 事件 {data['events']} 条 · 有底层观测 {data['backed']} · "
          f"没有 {data['unbacked']} · 编号都读不出 {data['unlabelled']}")
    if data["unbacked_by_source"]:
        print(f"  没有底层观测的事件按来源: {data['unbacked_by_source']}")
        for row in data["samples"]:
            print(f"    {row['record']:<12}{row['source']:<18}{row['title']}")
    print("  注：编号只做完全包含匹配；找不到计入「没有」，不推测。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
