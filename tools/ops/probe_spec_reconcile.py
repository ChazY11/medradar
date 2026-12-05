#!/usr/bin/env python3
"""对账：器械页的「规格条目」 vs spec_counts 表里该器械各 K 号之和。"""
import sqlite3
import sys

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

ref = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
radar = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True)

for di in ("00724995089511", "30840143904473", "03573026531003"):
    key = "di:" + di
    subs = [row[0] for row in ref.execute(
        "SELECT DISTINCT submission_number FROM udi_premarket WHERE device_key = ? ORDER BY 1", (key,))]
    if not subs:
        print(f"  {di}: 没有批文")
        continue
    marks = ",".join("?" for _ in subs)
    row = radar.execute(
        f"SELECT COUNT(*), COALESCE(SUM(specs), 0) FROM spec_counts WHERE identifier IN ({marks})", subs).fetchone()
    print(f"  {di}: 批文 {len(subs)} 个 · 表里命中 {row[0]} 个 · 规格合计 {row[1]:,}")
    print(f"     K 号: {subs[:6]}{' …' if len(subs) > 6 else ''}")
ref.close()
radar.close()
