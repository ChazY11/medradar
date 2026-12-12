#!/usr/bin/env python3
"""Which device classes does the monitored scope leave out - and are they noise or core equipment?

R118 established the conflict has one cause: admission applies scope discipline and the event path does not read it. R119
asks the next question, which decides whether that discipline is right.

实测 2026-12-12（近 30 天）：

```
在范围召回  10 条（OBJ 6 · QLG 2 · MKJ 1 · DRQ 1）
范围外召回 211 条 / 111 个产品代码 · 其中 77 个只出现一次
范围外频次前 8：MQV 11 · LRO 9 · MUJ 9 · OWB 8 · LNH 8 · GAL 8 · HNN 6 · NKG 6
```

**读代码本身说不出结论，读样本标题才行**：

```
MUJ  RayStation — Radiation Therapy Treatment Planning System
OWB  ARTIS One Angiographic X-Ray System
LNH  SIGNA Creator / SIGNA Explorer — MRI systems
OBJ  Novasight Hybrid System（在范围，血管内成像导管）
```

`MUJ` / `OWB` / `LNH` 是**核心大型设备**（放疗计划系统、血管造影 X 光、磁共振），却被判为「不是监控设备」。
所以问题不是「范围外的召回是噪声」，而是**监控族按「监护类设备」定义，与产品「全球医疗器械技术情报」的口径不一致**。

本工具只做两件事：给数、给样本标题。**判「该不该扩」是产品决定**，但它必须建立在「被排除的是什么」之上。

用法：
    python tools/ops/excluded_recall_codes.py
    python tools/ops/excluded_recall_codes.py --days 30 --top 12 --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter
from datetime import date, timedelta

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"


def tail_share(counts: dict[str, int]) -> float:
    """只出现一次的代码占比——范围决策要看形状：长尾说明没有漏掉某一个大家族，头部集中则说明有。"""
    if not counts:
        return 0.0
    return round(sum(1 for value in counts.values() if value == 1) / len(counts), 3)


def audit(radar: str = DEFAULT_RADAR, *, days: int = 30, top: int = 12) -> dict:
    since = (date.today() - timedelta(days=days)).isoformat()
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT o.source_record_id, o.title, a.decision, a.features"
            " FROM observation o JOIN admission_current a ON a.observation_id = o.observation_id"
            " WHERE o.source = 'openfda_recall' AND o.published_at >= ?", (since,)).fetchall()
    finally:
        connection.close()

    inside: Counter = Counter()
    outside: Counter = Counter()
    samples: dict[str, str] = {}
    for row in rows:
        try:
            features = json.loads(row["features"] or "{}")
        except ValueError:
            continue
        code = str((features.get("recall_screen") or {}).get("code") or "(none)")
        if row["decision"] == "EXCLUDED":
            outside[code] += 1
            samples.setdefault(code, str(row["title"] or "").splitlines()[0][:90])
        else:
            inside[code] += 1
    tail = sum(1 for count in outside.values() if count == 1)
    return {
        "days": days, "since": since,
        "in_scope": sum(inside.values()), "out_of_scope": sum(outside.values()),
        "in_scope_codes": dict(inside.most_common()),
        "out_codes_total": len(outside),
        "out_codes_once": tail,
        "out_tail_share": tail_share(dict(outside)),
        "top_out": [{"code": code, "count": count, "sample": samples.get(code, "")}
                    for code, count in outside.most_common(top)],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--top", type=int, default=12)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = audit(args.radar, days=args.days, top=args.top)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"近 {data['days']} 天召回（自 {data['since']}）：在范围 {data['in_scope']} 条 · "
          f"范围外 {data['out_of_scope']} 条")
    print(f"  在范围代码: {data['in_scope_codes'] or '无'}")
    print(f"  范围外 {data['out_codes_total']} 个代码 · 其中 {data['out_codes_once']} 个只出现一次（长尾）")
    print("  范围外频次最高（代码 · 条数 · 样本标题）：")
    for row in data["top_out"]:
        print(f"    {row['code']:<6}{row['count']:>4}  {row['sample']}")
    print("  注：本工具给数与样本，不判断该不该扩范围。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
