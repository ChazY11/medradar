#!/usr/bin/env python3
"""直接渲染 device_dossier，看专利卡的标注在不在；顺便打印 head.device_key 与 patents 是否命中。"""
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

from medradar.radar import device_view, pages  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

ref = UdiReference("/srv/medradar/reference_slim.db")
timeline = device_view.build(ref, "70681490225747", patents=True)
head = timeline.refs[0]
print("  head.device_key:", getattr(head, "device_key", None))
print("  patents 键:", list((timeline.patents or {}).keys()))
hit = (timeline.patents or {}).get(getattr(head, "device_key", ""))
print("  命中:", None if hit is None else f"gap={hit.gap!r} patents={hit.patents}")

html = pages.device_dossier(timeline, query="70681490225747")
print("  渲染结果里含「受让人未命中」:", "受让人未命中" in html)
index = html.find("专利</span>")
print("  专利卡 HTML:", html[max(0, index - 120):index + 40].replace("\n", " ")[-170:])
ref.close()
