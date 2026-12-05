#!/usr/bin/env python3
"""按「归一化后与本法人核心名完全相等」的规则，拆开集团级试验。"""
import re
import sqlite3
from collections import Counter

SUFFIX = {"INC", "LLC", "LTD", "CO", "CORP", "CORPORATION", "INCORPORATED", "COMPANY", "GMBH", "S A", "SA"}


def norm(value: str) -> str:
    text = re.sub(r"[^A-Z0-9 ]+", " ", str(value).upper())
    parts = [part for part in text.split() if part]
    while parts and parts[-1] in SUFFIX:
        parts.pop()
    return " ".join(parts)


conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
device_key = "di:70681490225747"
company = conn.execute("SELECT company_name FROM udi_device WHERE device_key = ? LIMIT 1", (device_key,)).fetchone()[0]
core = norm(company)
print(f"  公司 {company!r} → 核心名 {core!r}")

rows = conn.execute(
    "SELECT nct_id, lead_sponsor, query_key FROM trial").fetchall()
group = [row for row in rows if core.split()[0] in (row[1] or "").upper() or core.split()[0] in (row[2] or "")]
print(f"  该集团相关行 {len(group)} · 不同 NCT {len({r[0] for r in group})}")

own, other, blank = set(), set(), set()
for nct, sponsor, key in group:
    if not (sponsor or "").strip():
        blank.add(nct)
    elif norm(sponsor) == core:
        own.add(nct)
    else:
        other.add(nct)
print(f"  本法人（归一化完全相等）{len(own)} · 集团其它法人 {len(other)} · 申报人为空 {len(blank)}")
print(f"  合计 {len(own | other | blank)}")
print("  本法人样例:", sorted(own)[:5])
print("  其它法人样例:", sorted(other)[:5])
conn.close()
