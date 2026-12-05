#!/usr/bin/env python3
"""看 basis_check 现在到底比了哪些组、每组几项——找出比上一版少的三项。"""
import json
import subprocess
import sys

REL = "/srv/medradar/radar/releases/intel-v4-202611231850"
sys.path.insert(0, REL + "/tools")

import basis_check  # noqa: E402

result = basis_check.audit("http://127.0.0.1:8791", "/srv/medradar/reference_slim.db")
from collections import Counter

counts = Counter(str(item.get("group")) for item in result["checks"])
print(f"  合计 {len(result['checks'])} 项 · {len(counts)} 组")
for group, count in sorted(counts.items()):
    print(f"    {count:>2}  {group}")
print("  跳过:", result.get("skipped"))
