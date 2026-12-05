#!/usr/bin/env python3
"""看一份 510(k) sidecar 的真实结构，并找出「有章节」的比例。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")
from medradar.radar.device_view import summarise_document  # noqa: E402

root = Path("/srv/medradar/intel/corpus510k")
files = sorted(root.glob("510k_summary_*.json"))
print(f"  摘要数: {len(files):,}")

path = files[0]
print(f"  样例: {path.name} ({path.stat().st_size} 字节)")
data = json.loads(path.read_text(encoding="utf-8"))
print(f"  顶层键: {list(data)[:12]}")
for key, value in list(data.items())[:8]:
    size = len(value) if hasattr(value, "__len__") else value
    print(f"    {key}: {type(value).__name__} · {size}")

ident = path.stem.replace("510k_summary_", "")
summary = summarise_document(root, ident)
print(f"  summarise_document({ident}): sections={len(getattr(summary, 'sections', {}) or {})}")

# 扫前 2000 份，看有多少份真有章节
with_sections = 0
for candidate in files[:2000]:
    sid = candidate.stem.replace("510k_summary_", "")
    if getattr(summarise_document(root, sid), "sections", None):
        with_sections += 1
print(f"  前 2000 份里有章节的: {with_sections}")
