#!/usr/bin/env python3
"""用纯 SQL 复现页面的专利数（归一化受让人 + 只算 applicant 行），好让检查器独立核对。"""
import sqlite3

conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
cases = [
    ("07613327672398", "HOWMEDICA OSTEONICS", 8),
    ("07613327683653", None, None),
]
for di, key, want in cases:
    if key is None:
        company = conn.execute("SELECT company_name FROM udi_device WHERE di=? LIMIT 1", (di,)).fetchone()[0]
        key = " ".join(part for part in company.upper().replace(".", " ").split()
                       if part not in ("CORP", "INC", "LLC", "LTD", "CO", "CORPORATION", "INCORPORATED", "COMPANY"))
        print(f"  {di}: 推导键 {key!r}")
    row = conn.execute(
        "SELECT COUNT(DISTINCT patent_id) FROM bulk_patent_assignee"
        " WHERE organization_norm = ? AND assignee_type = 'applicant'", (key,)).fetchone()[0]
    print(f"    {di} · 键 {key!r} → SQL {row}（期望 {want if want is not None else '—'}）")
conn.close()
