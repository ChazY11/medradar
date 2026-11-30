#!/usr/bin/env python3
"""Find (and optionally drop) patent rows that contradict themselves.

Measured 2026-11-30 on the live reference store:

    assignee_id 'google-actual:'  365 rows   → the patent's applicant field names this company
    assignee_id 'google-query:'   681 rows   → this patent came back from a search for this name

The invariant holds exactly (0 rows on the wrong side), so the labels are trustworthy. What was wrong is 75 rows that
appear **twice for the same patent and the same company** - once as a search hit and once as the applicant:

    USD872456S1  BAUERFEIND  google-query:BAUERFEIND  +  google-actual:BAUERFEIND

A search hit for a company that is the applicant adds nothing, and it inflates the "检索命中" count with the company's
own patents. Two rules follow, and both are checkable:

  R1  every query_matched row must carry the `google-query:` marker, and no applicant row may carry it;
  R2  a query_matched row is noise when the same (patent, company) already has an applicant row.

    python3 tools/patent_hygiene.py                      # report
    python3 tools/patent_hygiene.py --apply              # delete the R2 rows (idempotent)
    python3 tools/patent_hygiene.py --json
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys

DEFAULT_DB = "/srv/medradar/reference_slim.db"

MARKER = "google-query:"

REDUNDANT_SQL = """
SELECT q.patent_id, q.organization_norm, q.assignee_id
FROM bulk_patent_assignee q
JOIN bulk_patent_assignee a
  ON a.patent_id = q.patent_id
 AND a.organization_norm = q.organization_norm
 AND COALESCE(a.assignee_type, 'applicant') <> 'query_matched'
WHERE q.assignee_type = 'query_matched'
"""


def _connect(path: str) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}", uri=True, timeout=60)


def report(con: sqlite3.Connection) -> dict[str, object]:
    def count(sql: str) -> int:
        try:
            return int(con.execute(sql).fetchone()[0] or 0)
        except sqlite3.Error:
            return -1

    redundant = con.execute(REDUNDANT_SQL).fetchall() if count(
        "SELECT COUNT(*) FROM sqlite_master WHERE name='bulk_patent_assignee'") else []
    return {
        "available": count("SELECT COUNT(*) FROM sqlite_master WHERE name='bulk_patent_assignee'") == 1,
        "applicant_rows": count("SELECT COUNT(*) FROM bulk_patent_assignee"
                                " WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'"),
        "query_rows": count("SELECT COUNT(*) FROM bulk_patent_assignee WHERE assignee_type='query_matched'"),
        # R1 - the marker invariant
        "query_without_marker": count(
            "SELECT COUNT(*) FROM bulk_patent_assignee WHERE assignee_type='query_matched'"
            f" AND assignee_id NOT LIKE '{MARKER}%'"),
        "applicant_with_marker": count(
            "SELECT COUNT(*) FROM bulk_patent_assignee WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'"
            f" AND assignee_id LIKE '{MARKER}%'"),
        # R2 - the redundant search hits
        "redundant": [{"patent_id": row[0], "organization_norm": row[1], "assignee_id": row[2]}
                      for row in redundant],
    }


def apply(con: sqlite3.Connection) -> int:
    """Delete the R2 rows. Returns how many were removed. Idempotent: a second run removes nothing."""
    before = report(con)["redundant"]
    if not before:
        return 0
    con.executemany(
        "DELETE FROM bulk_patent_assignee WHERE patent_id=? AND organization_norm=?"
        " AND assignee_type='query_matched'",
        [(row["patent_id"], row["organization_norm"]) for row in before])
    con.commit()
    return len(before)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    con = _connect(args.db)
    try:
        data = report(con)
        if not data["available"]:
            print("  bulk_patent_assignee 表不存在——这个库还没有导入过专利数据")
            return 2
        removed = apply(con) if args.apply else 0
        if args.apply:
            data = report(con)
        if args.json:
            print(json.dumps({**data, "removed": removed}, ensure_ascii=False, indent=2))
        else:
            print(f"  申请人口令行 {data['applicant_rows']} · 检索命中行 {data['query_rows']}")
            print(f"  标记不变量：query 缺标记 {data['query_without_marker']} 行 · applicant 带标记"
                  f" {data['applicant_with_marker']} 行")
            print(f"  纯噪声（同专利同公司已是申请人）: {len(data['redundant'])} 行"
                  + (f" · 本次删除 {removed}" if args.apply else " · 加 --apply 删除"))
            for row in data["redundant"][:5]:
                print(f"    {row['patent_id']:<14} {row['organization_norm']}")
        problems = data["query_without_marker"] or data["applicant_with_marker"] or data["redundant"]
        return 1 if problems else 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
