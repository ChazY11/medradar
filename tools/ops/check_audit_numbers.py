#!/usr/bin/env python3
"""核对审计证据行里的七个数字。"""
import sqlite3

c = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
print("   申请人记录", c.execute(
    "SELECT COUNT(*) FROM bulk_patent_assignee WHERE assignee_type='applicant'").fetchone()[0])
print("   受让人    ", c.execute("SELECT COUNT(DISTINCT organization) FROM bulk_patent_assignee").fetchone()[0])
print("   检索命中  ", c.execute("SELECT COUNT(*) FROM trial").fetchone()[0])
c.close()

rows = sum(1 for line in open("/srv/medradar/data/radar/nightly.jsonl", encoding="utf-8") if line.strip())
print("   nightly 行", rows)
