#!/usr/bin/env python3
"""Do the admission rules and the event stream agree about the same record?

R116 把 R115 取回的 36 条 12 月召回一路追到事件层，得到两个数：

```
观测 → 事件：36 / 36 都生成了 `safety_event`（例：Z-0573-2027 → 2026-12-08 · Focus Medical 召回 NaturaLase）
准入 → 决策：36 / 36 都是 EXCLUDED / LOW_RELEVANCE
```

**同一批记录，事件层说「该报」，准入层说「无关」。** 这不是数字对不上，而是**两个子系统对同一事实给了相反判断**——
对 L5 早期预警来说这是要命的：若准入是准的，事件在读噪声；若事件是准的，准入在丢安全性信号。

本工具不裁决谁对，先把**分歧量出来**：按记录号把两侧连起来，给出一致的条数与冲突的条数，并列出冲突样本。
判据：记录号必须完全一致（`recall:Z-0573-2027` 对 `Z-0573-2027` 归一化后比较），不做厂商名/日期模糊匹配。

用法：
    python tools/ops/admission_disagreement.py
    python tools/ops/admission_disagreement.py --source openfda_recall --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"

#: `recall:Z-0573-2027` / `Z-0573-2027` / `K253508` / `P970004`
RECORD = re.compile(r"([PKZ]-?\d{4,7}(?:-\d{4})?)")


def normalise(record: str) -> str:
    return record.replace("recall:", "").replace(" ", "").upper()


def records_in(text: str) -> set[str]:
    return {normalise(match.group(1)) for match in RECORD.finditer(text or "")}


def _reason_kind(reasons: str) -> str:
    """把准入的 
easons 归成少数几类——逐条读 470 个长句读不出模式，归类才看得出系统性失准。"""
    text = (reasons or "").lower()
    if "not a monitoring device" in text:
        return "out-of-scope product code"
    if "clinical prediction" in text:
        return "clinical prediction study"
    if "duplicate" in text:
        return "duplicate"
    if "not enough evidence" in text or "insufficient" in text:
        return "insufficient evidence"
    return "other"


def compare(radar: str, *, source: str | None = None, event_limit: int = 2000) -> dict:
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        events = connection.execute(
            "SELECT event_id, event_type, event_date, evidence_json FROM intel_event"
            " ORDER BY event_date DESC LIMIT ?", (event_limit,)).fetchall()
        query = ("SELECT o.observation_id, o.source, o.source_record_id, a.decision, a.tier, a.reasons"
                 " FROM observation o JOIN admission_current a ON a.observation_id = o.observation_id")
        params: tuple = ()
        if source:
            query += " WHERE o.source = ?"
            params = (source,)
        observations = connection.execute(query, params).fetchall()
    finally:
        connection.close()

    by_record: dict[str, dict] = {}
    for row in observations:
        key = normalise(str(row["source_record_id"] or "").split(":")[-1])
        if key:
            by_record[key] = {"decision": str(row["decision"] or ""), "tier": str(row["tier"] or ""),
                              "source": str(row["source"] or ""),
                              "reason": _reason_kind(str(row["reasons"] or ""))}

    agreed = conflicted = unmatched = 0
    samples = []
    for event in events:
        keys = records_in(str(event["evidence_json"] or ""))
        for key in keys:
            slot = by_record.get(key)
            if slot is None:
                unmatched += 1
                continue
            if slot["decision"] == "EXCLUDED":
                conflicted += 1
                if len(samples) < 8:
                    samples.append({"event": str(event["event_id"]), "record": key,
                                    "event_type": str(event["event_type"]),
                                    "event_date": str(event["event_date"])[:10],
                                    "decision": slot["decision"], "tier": slot["tier"]})
            else:
                agreed += 1
    # 按事件类型 × 准入理由归类：**要看的是「哪一类被系统性判为无关」**，不是 470 这个总数。
    table: dict[str, dict[str, int]] = {}
    for event in events:
        for key in records_in(str(event["evidence_json"] or "")):
            slot = by_record.get(key)
            verdict = "unknown" if slot is None else (
                "in-scope" if slot["decision"] != "EXCLUDED" else slot["reason"])
            bucket = table.setdefault(str(event["event_type"]), {})
            bucket[verdict] = bucket.get(verdict, 0) + 1
    return {"events_scanned": len(events), "records_known": len(by_record),
            "agreed": agreed, "conflicted": conflicted, "unmatched": unmatched,
            "samples": samples, "table": table}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--source", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = compare(args.radar, source=args.source)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"准入与事件的分歧 · 扫描事件 {data['events_scanned']} 条 · 已知记录 {data['records_known']} 个")
    print(f"  一致（非 EXCLUDED 且有事件）{data['agreed']} · 冲突（EXCLUDED 却有事件）{data['conflicted']}"
          f" · 事件引用了库里没有的记录 {data['unmatched']}")
    if data["conflicted"]:
        print("  冲突样本（准入说无关，事件流却已发布）：")
        for row in data["samples"]:
            print(f"    {row['record']:<16}{row['event_type']:<18}{row['event_date']}"
                  f" · 准入 {row['decision']}/{row['tier']}")
    print("  事件类型 × 准入判定（看哪一类被系统性判为无关）：")
    for event_type, bucket in sorted(data["table"].items(), key=lambda item: -sum(item[1].values())):
        parts = " · ".join(f"{key} {value}" for key, value in sorted(bucket.items(), key=lambda kv: -kv[1]))
        print(f"    {event_type:<20}{parts}")
    print("  注：本工具只量分歧，不裁决哪一侧正确。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
