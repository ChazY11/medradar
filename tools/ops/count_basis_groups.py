#!/usr/bin/env python3
"""按分组统计 basis_check 实际产出的检查项，用来确认改动没有悄悄丢项。"""
from __future__ import annotations

import importlib.util
import sys

spec = importlib.util.spec_from_file_location(
    "basis_check", "/srv/medradar/radar/releases/intel-v4-202611231850/tools/basis_check.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)  # type: ignore[union-attr]

import inspect
print("  签名:", inspect.signature(module.audit))
checks = module.audit("http://127.0.0.1:8791", "/srv/medradar/reference_slim.db")
if checks is None:
    print("  audit() 不可直接调用")
    sys.exit(1)
if isinstance(checks, dict):
    checks = checks.get("checks") or []
if isinstance(checks, tuple):
    checks = checks[0]

from collections import Counter
counts = Counter(str(item.get("group")) for item in checks)
for group, n in sorted(counts.items()):
    print(f"    {group:<28} {n}")
print(f"  合计 {len(checks)}")
