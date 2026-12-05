#!/usr/bin/env python3
"""找一台「公司确有专利」的器械：一次扫 udi_device 收公司名，再与受让人交集。"""
import sqlite3

conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)

orgs = {row[0].upper() for row in conn.execute(
    "SELECT DISTINCT organization FROM bulk_patent_assignee WHERE organization IS NOT NULL")}
print(f"  受让人 {len(orgs)} 家")

hits = []
for di, brand, company in conn.execute(
        "SELECT di, brand_name, company_name FROM udi_device WHERE di IS NOT NULL"):
    if company and company.upper() in orgs:
        hits.append((di, brand, company))
        if len(hits) >= 5:
            break
print(f"  命中的器械 {len(hits)} 台")
for di, brand, company in hits:
    row = conn.execute("""
        SELECT COUNT(*), MIN(p.patent_date), MAX(p.patent_date)
        FROM bulk_patent_assignee a JOIN bulk_patent p ON p.patent_id = a.patent_id
        WHERE UPPER(a.organization) = ?""", (company.upper(),)).fetchone()
    print(f"    {di} · {str(brand)[:22]:<22} · {str(company)[:24]:<24} · 专利 {row[0]} · {row[1]} → {row[2]}")
conn.close()
