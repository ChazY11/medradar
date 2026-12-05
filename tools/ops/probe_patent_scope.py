#!/usr/bin/env python3
"""页面 8 件 vs 全部关联 18 件：是口径差（applicant 限定）还是真的漏？"""
import sqlite3

conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
company = "Howmedica Osteonics Corp."
for label, extra in (("全部关联", ""),
                     ("仅 applicant", " AND a.assignee_type = 'applicant'"),
                     ("仅非 applicant", " AND a.assignee_type <> 'applicant'")):
    row = conn.execute(
        f"SELECT COUNT(*), COUNT(DISTINCT a.patent_id) FROM bulk_patent_assignee a"
        f" JOIN bulk_patent p ON p.patent_id = a.patent_id"
        f" WHERE UPPER(a.organization) = ?{extra}", (company.upper(),)).fetchone()
    print(f"  {label:<14} 行 {row[0]:>3} · 不同专利 {row[1]:>3}")
print("  assignee_type 分布:", conn.execute(
    "SELECT assignee_type, COUNT(*) FROM bulk_patent_assignee WHERE UPPER(organization)=? GROUP BY 1",
    (company.upper(),)).fetchall())
conn.close()
