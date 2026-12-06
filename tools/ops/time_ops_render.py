#!/usr/bin/env python3
"""把 /ops 的数据准备好，然后单独量 ops_page() 的渲染耗时。"""
import sys
import time

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from pathlib import Path

from medradar.radar import coverage, data_inventory, nightly, pages  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

corpus = Path("/srv/medradar/intel/corpus510k")
store = UdiReference("/srv/medradar/reference_slim.db")

started = time.perf_counter()
data = coverage.coverage(store, corpus_dir=corpus)
print(f"  coverage              {time.perf_counter() - started:6.2f} s")

started = time.perf_counter()
units = pages._count_units_block(store)
print(f"  count_units           {time.perf_counter() - started:6.2f} s")

started = time.perf_counter()
stock = data_inventory.inventory(now=time.time())
print(f"  inventory             {time.perf_counter() - started:6.2f} s")

started = time.perf_counter()
night = nightly.read("/srv/medradar/data/radar")
print(f"  nightly.read          {time.perf_counter() - started:6.2f} s")
store.close()

started = time.perf_counter()
html = pages.ops_page(data=data, inventory=stock, night=night, count_units=units,
                      radar_dir="/srv/medradar/data/radar")
print(f"  ops_page()            {time.perf_counter() - started:6.2f} s · {len(html):,} 字节")
