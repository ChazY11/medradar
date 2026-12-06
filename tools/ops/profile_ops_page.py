#!/usr/bin/env python3
"""profile /ops 的渲染，找出 21 秒花在哪。"""
import cProfile
import io
import inspect
import pstats
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import pages  # noqa: E402

print("  ops 相关入口:", [n for n in dir(pages) if "ops" in n.lower()][:8])
render = getattr(pages, "ops_page", None)
if render is None:
    raise SystemExit("找不到 ops_page")
print("  签名:", inspect.signature(render))

profile = cProfile.Profile()
profile.enable()
try:
    html = render()
except TypeError:
    kwargs = {}
    sig = inspect.signature(render)
    for name, param in sig.parameters.items():
        if param.default is inspect.Parameter.empty:
            kwargs[name] = None
    print("  用空参数重试:", kwargs)
    html = render(**kwargs)
profile.disable()
print(f"  结果字节 {len(html) if isinstance(html, str) else '?'}")

stream = io.StringIO()
pstats.Stats(profile, stream=stream).sort_stats("cumulative").print_stats(18)
for line in stream.getvalue().splitlines()[4:30]:
    print("  " + line[:120])
