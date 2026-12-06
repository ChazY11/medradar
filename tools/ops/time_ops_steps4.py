#!/usr/bin/env python3
"""量 /ops 路由里最后的四块：daily_series、patent_nights、patent_weeks、tunnel_rows。"""
import sys
import time

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import nightly, pages  # noqa: E402
from medradar.radar.patent_status import daily_series  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

RADAR = "/srv/medradar/data/radar"


def timeit(label, fn):
    started = time.perf_counter()
    try:
        value = fn()
        note = f"{type(value).__name__} {len(value) if hasattr(value, '__len__') else ''}"
    except Exception as error:  # noqa: BLE001
        note = f"{type(error).__name__}: {str(error)[:70]}"
    print(f"    {label:<30} {time.perf_counter() - started:7.2f} s  {note}")


store = UdiReference("/srv/medradar/reference_slim.db")
timeit("daily_series(days=7)", lambda: daily_series(store, days=7))
store.close()
timeit("patent_nights", lambda: nightly.patent_nights(RADAR).get("nights"))
timeit("patent_weeks", lambda: nightly.patent_weeks(RADAR))
timeit("pages._tunnel_rows()", lambda: pages._tunnel_rows())
