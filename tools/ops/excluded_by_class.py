#!/usr/bin/env python3
"""Classify the excluded recalls by **device class**, so the scope question is a decision with numbers.

R119 showed the excluded stream contains MRI scanners and radiotherapy planning systems. 211 records in 30 days is not a
decidable number on its own - 「more」 is not a quantity. Grouping into device classes makes the cost of widening the scope
concrete:

    影像（MRI/CT/X 光/超声/造影/内镜/OCT）· 放疗（加速器/计划系统/近距离治疗）
    监护（监护仪/血氧/心电/生命体征）· 耗材（缝线/手套/敷料/管路/套件）· 其它未归类

判据只用标题里的厂家原文关键词，**命中不了就归 `unclassified`，不猜**：一个把「导管」猜成「影像」的规则会让整张表失去意义。

用法：
    python tools/ops/excluded_by_class.py
    python tools/ops/excluded_by_class.py --days 30 --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from collections import Counter
from datetime import date, timedelta

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"

#: Ordered: the first class whose pattern matches wins, so the more specific classes come first.
CLASSES: tuple[tuple[str, re.Pattern], ...] = (
    ("放疗", re.compile(r"radiation therapy|radiotherapy|linear accelerator|linac|treatment planning|"
                        r"brachytherapy|proton therapy|raystation|monaco|eclipse treatment", re.I)),
    ("影像", re.compile(r"\bmri\b|magnetic resonance|\bct\b|computed tomography|angiograph|fluoroscop|"
                        r"x-ray|radiograph|ultrasound|sonograph|mammograph|\bpet\b|oct\b|optical coherence|"
                        r"endoscop|artis|signa|revolution|somaton|scanner", re.I)),
    ("监护", re.compile(r"\bmonitor\b|oximet|\becg\b|\bekg\b|vital sign|capnograph|patient monitor", re.I)),
    ("耗材", re.compile(r"suture|glove|dressing|gauze|tubing|extension set|kits?\b|syringe|putty|cement|"
                        r"blade|needle|catheter|guidewire|guide wire|stent", re.I)),
)


def classify(title: str) -> str:
    """Device class from the manufacturer's own wording, or `unclassified` rather than a guess."""
    text = title or ""
    for name, pattern in CLASSES:
        if pattern.search(text):
            return name
    return "unclassified"


def report(radar: str = DEFAULT_RADAR, *, days: int = 30) -> dict:
    since = (date.today() - timedelta(days=days)).isoformat()
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT o.title, a.decision FROM observation o"
            " JOIN admission_current a ON a.observation_id = o.observation_id"
            " WHERE o.source = 'openfda_recall' AND o.published_at >= ?", (since,)).fetchall()
    finally:
        connection.close()

    inside: Counter = Counter()
    outside: Counter = Counter()
    samples: dict[str, str] = {}
    for row in rows:
        name = classify(str(row["title"] or ""))
        target = outside if row["decision"] == "EXCLUDED" else inside
        target[name] += 1
        samples.setdefault(f"{row['decision']}:{name}", str(row["title"] or "").splitlines()[0][:88])
    total_out = sum(outside.values())
    return {
        "days": days, "since": since,
        "in_scope": dict(inside.most_common()), "out_scope": dict(outside.most_common()),
        "in_total": sum(inside.values()), "out_total": total_out,
        "widening": {name: {"count": count,
                            "share": round(count / total_out, 3) if total_out else 0.0,
                            "sample": samples.get("EXCLUDED:" + name, "")}
                     for name, count in outside.most_common()},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = report(args.radar, days=args.days)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"近 {data['days']} 天召回按设备类别（自 {data['since']}）：在范围 {data['in_total']} 条 · "
          f"范围外 {data['out_total']} 条")
    print(f"  在范围类别: {data['in_scope'] or '无'}")
    print("  范围外类别（条数 · 占比 · 样本标题）：")
    for name, slot in data["widening"].items():
        print(f"    {name:<6}{slot['count']:>4}  {slot['share'] * 100:>5.1f}%  {slot['sample']}")
    imaging = data["widening"].get("影像", {}).get("count", 0)
    therapy = data["widening"].get("放疗", {}).get("count", 0)
    print(f"  若纳入影像+放疗：每月多 {imaging + therapy} 条召回（当前在范围 {data['in_total']} 条）")
    print("  注：归类只依据标题原文关键词，命中不了归 unclassified，不猜。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
