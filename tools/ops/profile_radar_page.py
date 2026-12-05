#!/usr/bin/env python3
"""绕过缓存直接调 /radar 的处理函数，用 cProfile 看时间花在哪（不用 TestClient）。"""
import cProfile
import io
import pstats
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar.cache_switch import CACHE_BYPASS  # noqa: E402

CACHE_BYPASS.set(True)

from medradar.radar import pages  # noqa: E402

# 找到 radar 页的渲染入口
candidates = [name for name in dir(pages) if "radar" in name.lower()]
print("  radar 相关入口:", candidates)

render = getattr(pages, "radar_page", None) or getattr(pages, "radar_dashboard", None)
if render is None:
    raise SystemExit("找不到 radar 渲染函数")

profile = cProfile.Profile()
profile.enable()
try:
    html = render()
except TypeError as error:
    print("  需要参数:", error)
    raise
profile.disable()
print(f"  渲染字节 {len(html):,}")

stream = io.StringIO()
pstats.Stats(profile, stream=stream).sort_stats("cumulative").print_stats(14)
for line in stream.getvalue().splitlines()[4:24]:
    print("  " + line[:120])
