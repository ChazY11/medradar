#!/usr/bin/env python3
"""找一台「批文行数 ≠ 不同批文号」的器械，并看器械页的规格条目从哪张表来。"""
import sqlite3

c = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)

print("  --- 行数与去重数不等的器械 ---")
rows = c.execute("""
    SELECT p.device_key, COUNT(*) n, COUNT(DISTINCT p.submission_number) d
    FROM udi_premarket p GROUP BY p.device_key HAVING n > d ORDER BY n DESC LIMIT 5
""").fetchall()
for key, n, d in rows:
    print(f"    {key} 行 {n} · 不同批文号 {d}")

print("  --- 与规格相关的表 ---")
tabs = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]
for name in sorted(tabs):
    if any(token in name.lower() for token in ("spec", "summary", "k510", "clearance")):
        cols = [r[1] for r in c.execute(f"PRAGMA table_info({name})")]
        count = c.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
        print(f"    {name}: {count:,} 行 · {', '.join(cols[:6])}")
c.close()
