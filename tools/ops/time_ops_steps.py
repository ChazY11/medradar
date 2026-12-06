#!/usr/bin/env python3
"""逐个量 /ops 路由里的几个取数步骤，找出 21 秒的大头。"""
import sys
import time

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from pathlib import Path

from medradar.radar import coverage, data_inventory  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

CORPUS = Path("/srv/medradar/data/radar/corpus")
if not CORPUS.is_dir():
    for candidate in ("/srv/medradar/intel/corpus510k", "/srv/medradar/data/fda"):
        if Path(candidate).is_dir():
            CORPUS = Path(candidate)
            break
print("  语料目录:", CORPUS)


def timeit(label, fn):
    started = time.perf_counter()
    try:
        value = fn()
        note = f"{type(value).__name__}"
    except Exception as error:  # noqa: BLE001
        note = f"{type(error).__name__}: {error}"
    print(f"    {label:<28} {time.perf_counter() - started:7.2f} s  {note}")


timeit("data_inventory.inventory", lambda: data_inventory.inventory(now=time.time()))
timeit("Path.glob 语料文件", lambda: sum(1 for _ in CORPUS.rglob("*")))
timeit("打开参考库", lambda: UdiReference("/srv/medradar/reference_slim.db"))

store = UdiReference("/srv/medradar/reference_slim.db")
timeit("coverage()", lambda: coverage.coverage(store, corpus_dir=CORPUS))
store.close()
