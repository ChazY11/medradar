#!/usr/bin/env python3
"""给 basis_check 的取数打点：按 URL 统计耗时与次数，找出 17 秒的去处。"""
import collections
import sys
import time

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")
sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850/tools")

import basis_check  # noqa: E402

timings: "collections.Counter[str]" = collections.Counter()
counts: "collections.Counter[str]" = collections.Counter()
original = basis_check._fetch


def timed(base: str, path: str, timeout: float = 90.0):
    started = time.perf_counter()
    try:
        return original(base, path, timeout=timeout)
    finally:
        timings[path] += time.perf_counter() - started
        counts[path] += 1


basis_check._fetch = timed
started = time.perf_counter()
result = basis_check.audit("http://127.0.0.1:8791", "/srv/medradar/reference_slim.db")
total = time.perf_counter() - started

print(f"  合计 {total:.1f} s · {len(result['checks'])} 项 · {result['summary']}")
print(f"  取数合计 {sum(timings.values()):.1f} s · {sum(counts.values())} 次请求 · {len(counts)} 个不同 URL")
print("  最贵的 10 个 URL:")
for path, seconds in timings.most_common(10):
    print(f"    {seconds:6.2f} s ×{counts[path]:<2} {path[:72]}")
