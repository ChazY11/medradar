#!/usr/bin/env python3
"""看最近一次夜间运行的每一步与结果。"""
import json
from collections import OrderedDict

path = "/srv/medradar/data/radar/nightly.jsonl"
rows = []
with open(path, encoding="utf-8") as handle:
    for line in handle:
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            pass

runs: "OrderedDict[str, list[dict]]" = OrderedDict()
for row in rows:
    key = row.get("run_id") or str(row.get("at", ""))[:10]
    runs.setdefault(key, []).append(row)

print(f"  记录 {len(rows)} 行 · 运行 {len(runs)} 次")
for key in list(runs)[-2:]:
    steps = runs[key]
    ok = sum(1 for s in steps if s.get("status") == "ok")
    print(f"\n  运行 {key} · {len(steps)} 步 · ok {ok}")
    for step in steps:
        print(f"    {str(step.get('step','?')):<22} {str(step.get('status','?')):<6} {str(step.get('detail',''))[:52]}")
