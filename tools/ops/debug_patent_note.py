#!/usr/bin/env python3
"""在 /tmp 的副本里插一行调试打印，渲染一次，看 device_dossier 内部到底取到什么。"""
import re
import shutil
import sys
from pathlib import Path

REL = Path("/srv/medradar/radar/releases/intel-v4-202611231850")
TMP = Path("/tmp/dbg_release")
if TMP.exists():
    shutil.rmtree(TMP)
shutil.copytree(REL / "medradar", TMP / "medradar")

target = TMP / "medradar" / "radar" / "pages.py"
text = target.read_text(encoding="utf-8")
needle = '    _patent_gap = str(getattr(patents, "gap", "") or "")'
assert needle in text
text = text.replace(
    needle,
    '    print(f"  [debug] patents={type(patents).__name__} gap={getattr(patents, \'gap\', None)!r} '
    'value={getattr(patents, \'patents\', None)!r}")\n' + needle, 1)
target.write_text(text, encoding="utf-8")

sys.path.insert(0, str(TMP))
for name in list(sys.modules):
    if name.startswith("medradar"):
        del sys.modules[name]

from medradar.radar import device_view, pages  # noqa: E402
from medradar.radar.reference import UdiReference  # noqa: E402

ref = UdiReference("/srv/medradar/reference_slim.db")
timeline = device_view.build(ref, "70681490225747", patents=True)
html = pages.device_dossier(timeline, query="70681490225747")
print("  含「受让人未命中」:", "受让人未命中" in html)
ref.close()
