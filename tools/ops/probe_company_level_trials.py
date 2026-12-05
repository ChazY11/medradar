#!/usr/bin/env python3
"""量：公司级（sponsor_query）的试验数里，申报人又有多少真的是这一法人。"""
import re
import sqlite3

SUFFIX = {"INC", "LLC", "LTD", "CO", "CORP", "CORPORATION", "INCORPORATED", "COMPANY", "GMBH", "SA", "S", "A", "BV", "NV", "AG"}


def core(value: str) -> str:
    text = re.sub(r"[^A-Z0-9 ]+", " ", str(value or "").upper())
    parts = [p for p in text.split() if p]
    while parts and parts[-1] in SUFFIX:
        parts.pop()
    return " ".join(parts)


conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
print("  各 query_key 的规模（前 8）:")
for key, rows, ncts in conn.execute(
        "SELECT query_key, COUNT(*), COUNT(DISTINCT nct_id) FROM trial GROUP BY 1 ORDER BY 2 DESC LIMIT 8"):
    print(f"    {str(key)[:34]:<34} 行 {rows:>5} · NCT {ncts:>5}")

print("\n  公司级候选：key 里带 CORP/INC 之类（=全名键）的样本")
for key, rows in conn.execute(
        "SELECT query_key, COUNT(*) FROM trial WHERE query_key LIKE '%CORP%' OR query_key LIKE '%INC%'"
        " GROUP BY 1 ORDER BY 2 DESC LIMIT 5"):
    own = other = blank = 0
    for nct, sponsor in conn.execute(
            "SELECT nct_id, lead_sponsor FROM trial WHERE query_key = ?", (key,)):
        if not str(sponsor or "").strip():
            blank += 1
        elif core(sponsor) == core(key):
            own += 1
        else:
            other += 1
    print(f"    {key:<30} 行 {rows:>4} · 申报人=本键核心名 {own:>4} · 其它 {other:>4} · 空 {blank:>3}")
conn.close()
