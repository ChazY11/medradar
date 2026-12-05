#!/usr/bin/env python3
"""给 basis_check 的每一段计时：先看钱花在哪，再决定怎么省。

用法（在服务器上）：/srv/medradar/radar-venv/bin/python tools/ops/time_basis_check.py
"""
from __future__ import annotations

import os
import sqlite3
import sys
import time
import urllib.request

DB = os.environ.get("MEDRADAR_BASIS_DB") or "/srv/medradar/reference_slim.db"
BASE = os.environ.get("MEDRADAR_BASIS_BASE") or "http://127.0.0.1:8791"

PAGES = [
    "/", "/areas", "/code?code=FPA", "/trials", "/preprints",
    "/compare?q=Medtronic,Stryker", "/company?q=Medtronic",
    "/device?query=36927675519888", "/map", "/lineage", "/ops", "/radar",
]

QUERIES = [
    ("udi_device COUNT(*)", "SELECT COUNT(*) FROM udi_device"),
    ("udi_device COUNT(DISTINCT device_key)", "SELECT COUNT(DISTINCT device_key) FROM udi_device"),
    ("udi_premarket COUNT(*)", "SELECT COUNT(*) FROM udi_premarket"),
    ("udi_premarket COUNT(DISTINCT submission_number)", "SELECT COUNT(DISTINCT submission_number) FROM udi_premarket"),
    ("trial COUNT(*)", "SELECT COUNT(*) FROM trial"),
    ("trial COUNT(DISTINCT nct_id)", "SELECT COUNT(DISTINCT nct_id) FROM trial"),
    ("bulk_patent_assignee COUNT(*)", "SELECT COUNT(*) FROM bulk_patent_assignee"),
    ("bulk_patent_assignee applicant", "SELECT COUNT(*) FROM bulk_patent_assignee WHERE assignee_type = 'applicant'"),
    ("specialty_stats",
     "SELECT COUNT(*), SUM(devices) FROM specialty_stats"),
    ("paper_field distinct", "SELECT COUNT(DISTINCT specialty) FROM paper_field"),
    ("udi_device LIKE %FPA%", "SELECT COUNT(*) FROM udi_device WHERE UPPER(product_codes) LIKE '%FPA%'"),
]


def main() -> int:
    print(f"  DB {DB}")
    conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("  --- SQL ---")
    total_sql = 0.0
    for label, sql in QUERIES:
        t0 = time.perf_counter()
        try:
            row = conn.execute(sql).fetchone()
        except sqlite3.Error as exc:
            print(f"    {label:<42} 失败 {exc}")
            continue
        dt = time.perf_counter() - t0
        total_sql += dt
        print(f"    {label:<42} {dt:6.2f}s  {row if row else ''}")
    conn.close()
    print(f"  SQL 合计 {total_sql:.2f}s")

    print("  --- 页面 ---")
    total_page = 0.0
    for path in PAGES:
        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(BASE + path, timeout=120) as resp:
                resp.read()
            ok = resp.status
        except Exception as exc:  # noqa: BLE001
            ok = f"失败 {exc}"
        dt = time.perf_counter() - t0
        total_page += dt
        print(f"    {path:<44} {dt:6.2f}s  {ok}")
    print(f"  页面合计 {total_page:.2f}s")
    print(f"  两者相加 {total_sql + total_page:.2f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
