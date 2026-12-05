#!/usr/bin/env python3
"""量 510(k) 语料：位置、份数、单份抽取耗时。决定「规格数」能否落成可比对的表。

语料是 `510k_summary_<K号>.json` 的 sidecar 目录，函数在 device_view 里。
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar.device_view import summarise_document  # noqa: E402
from medradar.radar.specs import specs_from_sections  # noqa: E402

CANDS = ["/srv/medradar/intel/corpus510k", "/srv/medradar/data/radar/510k", "/srv/medradar/data/510k"]
root = next((Path(p) for p in CANDS if Path(p).is_dir()), None)
if root is None:
    print("  没找到语料目录，候选:", CANDS)
    # 退一步：从服务端环境里找
    import subprocess
    out = subprocess.run(["bash", "-lc", "ls -d /srv/medradar/*/510k* /srv/medradar/*/*/510k* 2>/dev/null | head -5"],
                         capture_output=True, text=True).stdout.strip()
    print("  机器上像语料的位置:", out or "（无）")
    raise SystemExit(1)

files = sorted(root.glob("510k_summary_*.json"))
print(f"  语料根: {root}")
print(f"  摘要数: {len(files):,}")
print(f"  总大小: {sum(f.stat().st_size for f in files)/1e6:.1f} MB")

total = 0.0
shown = 0
for path in files[:3]:
    ident = path.stem.replace("510k_summary_", "")
    t0 = time.perf_counter()
    summary = summarise_document(root, ident)
    sections = getattr(summary, "sections", {}) or {}
    found = specs_from_sections(ident, sections).to_dict() if sections else {}
    dt = time.perf_counter() - t0
    total += dt
    shown += 1
    print(f"    {ident}: 章节 {len(sections)} · 规格 {found.get('count')} · 拒绝 {found.get('rejected_implausible')} · {dt*1000:.1f} ms")
if shown:
    per = total / shown
    print(f"  单份平均 {per*1000:.1f} ms → {len(files):,} 份约 {per*len(files)/60:.1f} 分钟")
