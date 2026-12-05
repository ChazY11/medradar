#!/usr/bin/env python3
"""找一台公司 key 顶在上限的器械（拿它当检查样本）。"""
import sqlite3

conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
capped = [row[0] for row in conn.execute(
    "SELECT query_key FROM trial GROUP BY 1 HAVING COUNT(*) >= 200 ORDER BY COUNT(*) DESC")]
print(f"  顶在上限的 key: {capped}")

for wanted in ("ZIMMER", "STRYKER"):
    row = conn.execute(
        "SELECT di, brand_name, company_name FROM udi_device"
        " WHERE UPPER(company_name) LIKE ? AND di IS NOT NULL LIMIT 1", (f"%{wanted}%",)).fetchone()
    if row:
        print(f"  {wanted}: DI {row[0]} · {str(row[1])[:28]} · {row[2]}")
conn.close()
