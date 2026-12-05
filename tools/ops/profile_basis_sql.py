#!/usr/bin/env python3
"""跑一次 basis_check，并按耗时列出最慢的 SQL。

sqlite3.Connection 是不可变的，所以用工厂替换 sqlite3.connect，返回一个包装了 execute 的子类。
"""
from __future__ import annotations

import importlib.util
import sqlite3
import time

SLOW: list[tuple[float, str]] = []


class TimedConnection(sqlite3.Connection):
    def execute(self, sql, *args, **kwargs):  # noqa: ANN001
        t0 = time.perf_counter()
        try:
            return super().execute(sql, *args, **kwargs)
        finally:
            dt = time.perf_counter() - t0
            if dt >= 0.05:
                SLOW.append((dt, " ".join(str(sql).split())[:150]))


_real_connect = sqlite3.connect


def timed_connect(*args, **kwargs):  # noqa: ANN001
    kwargs["factory"] = TimedConnection
    return _real_connect(*args, **kwargs)


sqlite3.connect = timed_connect  # type: ignore[assignment]

spec = importlib.util.spec_from_file_location(
    "basis_check", "/srv/medradar/radar/releases/intel-v4-202611231850/tools/basis_check.py")
module = importlib.util.module_from_spec(spec)
t0 = time.perf_counter()
spec.loader.exec_module(module)  # type: ignore[union-attr]
module.main()
main_dt = time.perf_counter() - t0

print(f"\n  总计 {main_dt:.2f}s")
print(f"  ≥0.05s 的 SQL 共 {len(SLOW)} 条，合计 {sum(d for d, _ in SLOW):.2f}s")
print("  --- 最慢 12 条 ---")
for dt, sql in sorted(SLOW, reverse=True)[:12]:
    print(f"    {dt:6.2f}s  {sql}")
