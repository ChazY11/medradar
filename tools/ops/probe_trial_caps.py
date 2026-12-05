#!/usr/bin/env python3
"""有多少试验 query_key 顶在 200 上限？页面对这些有没有写明「上限」。"""
import sqlite3

conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)

total = conn.execute("SELECT COUNT(DISTINCT query_key) FROM trial").fetchone()[0]
capped = conn.execute(
    "SELECT query_key, COUNT(*) FROM trial GROUP BY 1 HAVING COUNT(*) >= 200 ORDER BY 2 DESC").fetchall()
print(f"  query_key 共 {total} 个 · 顶在 200 的有 {len(capped)} 个")
for key, rows in capped[:12]:
    reported = conn.execute(
        "SELECT reported FROM trial_query_total WHERE query_key = ?", (key,)).fetchone()
    print(f"    {str(key)[:30]:<30} 行 {rows:>4} · 自报 {reported[0] if reported else '（无记录）'}")

print("\n  有没有自报总数大于已抓的（= 真的被截断）:")
rows = conn.execute(
    "SELECT query_key, reported, fetched FROM trial_query_total WHERE reported > fetched ORDER BY reported - fetched DESC LIMIT 8").fetchall()
for key, reported, fetched in rows:
    print(f"    {str(key)[:30]:<30} 自报 {reported:>5} · 已抓 {fetched:>4} · 缺 {reported - fetched:>5}")
print(f"    共 {len(rows)} 个（前 8 条）")
conn.close()
