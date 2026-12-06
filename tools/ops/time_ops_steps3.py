#!/usr/bin/env python3
"""量 /ops 剩下的历史汇总与专利/探针读取。"""
import sys
import time

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import pages  # noqa: E402


def timeit(label, fn):
    started = time.perf_counter()
    try:
        value = fn()
        note = f"{type(value).__name__} {len(value) if hasattr(value, '__len__') else ''}"
    except Exception as error:  # noqa: BLE001
        note = f"{type(error).__name__}: {str(error)[:70]}"
    print(f"    {label:<38} {time.perf_counter() - started:7.2f} s  {note}")


timeit("_ops_history_summary(7)", lambda: pages._ops_history_summary(7))

for name in ("_patent_days", "_patent_nights", "_patent_weeks", "_tunnel_history", "_entry_probe"):
    fn = getattr(pages, name, None)
    if fn:
        import inspect

        print(f"    {name}: {inspect.signature(fn)}")
