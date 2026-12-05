#!/usr/bin/env python3
"""量：集团级试验里，申报人字段能区分出「本法人」与「集团其它法人」吗？"""
import sqlite3

conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)

di = "70681490225747"
company = conn.execute("SELECT company_name FROM udi_device WHERE di = ? LIMIT 1", (di,)).fetchone()[0]
print(f"  器械 {di} · 公司 {company!r}")

# 该器械的 sponsor 查询键（与页面同一来源：trial 表按 query_key 分组）
keys = conn.execute(
    "SELECT query_key, COUNT(*) FROM trial WHERE UPPER(lead_sponsor) LIKE ? GROUP BY 1 ORDER BY 2 DESC LIMIT 6",
    ("%MEDTRONIC%",)).fetchall()
print("  query_key 分布（按 MEDTRONIC 近似）:", [(k, n) for k, n in keys][:6])

rows = conn.execute(
    "SELECT nct_id, lead_sponsor FROM trial WHERE UPPER(lead_sponsor) LIKE '%MEDTRONIC%'").fetchall()
print(f"  命中的试验行 {len(rows)} · 不同 NCT {len({r[0] for r in rows})}")
from collections import Counter
sponsors = Counter((r[1] or "").strip() for r in rows)
print("  申报人写法（前 10）:")
for name, count in sponsors.most_common(10):
    print(f"    {count:>5}  {name[:56]}")
conn.close()
