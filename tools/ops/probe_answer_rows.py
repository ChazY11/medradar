#!/usr/bin/env python3
"""核对 /answer 的行数/去重数/合并数。"""
import sqlite3

conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
pattern = "%MEDTRONIC%"
rows = conn.execute(
    "SELECT COUNT(*) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
    (pattern, pattern)).fetchone()[0]
distinct = conn.execute(
    "SELECT COUNT(DISTINCT nct_id) FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?",
    (pattern, pattern)).fetchone()[0]
merged_rows = rows - distinct
print(f"  行 {rows:,} · 去重 {distinct:,} · 合并 {merged_rows:,}")
print(f"  页面说：1,097 行 / 964 个 / 133 行")

# 合并数还有两种可能口径
pairs = conn.execute(
    "SELECT COUNT(*) FROM (SELECT nct_id FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?"
    " GROUP BY nct_id HAVING COUNT(*) > 1)", (pattern, pattern)).fetchone()[0]
extra = conn.execute(
    "SELECT SUM(c - 1) FROM (SELECT COUNT(*) c FROM trial WHERE title LIKE ? OR lead_sponsor LIKE ?"
    " GROUP BY nct_id)", (pattern, pattern)).fetchone()[0]
print(f"  重复的 NCT 个数 {pairs:,} · 多出来的行数 {extra:,}")
conn.close()
