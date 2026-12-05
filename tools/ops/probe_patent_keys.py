#!/usr/bin/env python3
"""器械页的专利卡为什么没有标注：看 timeline.patents 的键与 first_key 是否对得上。"""
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import device_view  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

ref = UdiReference("/srv/medradar/reference_slim.db")
timeline = device_view.build(ref, "70681490225747", patents=True)
print("  refs:", [getattr(r, "device_key", None) for r in (timeline.refs or [])][:3])
print("  patents 键:", list((timeline.patents or {}).keys())[:5])
print("  gaps:", list(timeline.gaps or [])[:8])
for key, value in (timeline.patents or {}).items():
    print(f"    {key} → available={value.available} patents={value.patents} gap={value.gap!r}")
ref.close()
