#!/usr/bin/env python3
"""三件事：patents 的类型、gap 取值、card() 对中文标注的渲染。"""
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import device_view, pages  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

ref = UdiReference("/srv/medradar/reference_slim.db")
timeline = device_view.build(ref, "70681490225747", patents=True)
patents = (timeline.patents or {}).get("di:70681490225747")
print("  类型:", type(patents).__name__)
print("  getattr gap:", repr(getattr(patents, "gap", "缺少属性")))
print("  dict 取值:", (patents or {}).get("gap") if isinstance(patents, dict) else "（不是 dict）")
print("  card(0,'专利','受让人未命中') →", pages.card(0, "专利", "受让人未命中"))
print("  card(1,'在研试验','集团级') →", pages.card(1678, "在研试验", "集团级"))
ref.close()
