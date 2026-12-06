#!/usr/bin/env python3
"""量 /ops 路由里剩下的步骤：count_units、freshness.tables、nightly、history、patent 系列。"""
import sys
import time

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import pages  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402


def timeit(label, fn):
    started = time.perf_counter()
    try:
        value = fn()
        note = f"{type(value).__name__} {len(value) if hasattr(value, '__len__') else ''}"
    except Exception as error:  # noqa: BLE001
        note = f"{type(error).__name__}: {str(error)[:60]}"
    print(f"    {label:<34} {time.perf_counter() - started:7.2f} s  {note}")


store = UdiReference("/srv/medradar/reference_slim.db")
timeit("_count_units_block(store)", lambda: pages._count_units_block(store))

from medradar.radar import freshness  # noqa: E402

timeit("freshness.tables(store)", lambda: freshness.tables(store))
store.close()

from medradar.radar import nightly  # noqa: E402

timeit("nightly.read()", lambda: nightly.read("/srv/medradar/data/radar"))

from medradar.radar import data_inventory  # noqa: E402

timeit("data_inventory.inventory", lambda: data_inventory.inventory(now=time.time()))

for name in ("_ops_history_summary", "_ops_verdict"):
    fn = getattr(pages, name, None)
    if fn:
        import inspect

        print(f"    {name} 签名: {inspect.signature(fn)}")
