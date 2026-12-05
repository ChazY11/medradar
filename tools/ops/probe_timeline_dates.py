#!/usr/bin/env python3
"""时间线能否放进批文与专利：查两处可能的日期来源。

1. 510(k) 摘要（sidecar / DocumentSummary）里有没有决定日期；
2. 专利表（bulk_patent）有没有公开/授权日期。
"""
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "/srv/medradar/radar/releases/intel-v4-202611231850")

CORPUS = Path("/srv/medradar/intel/corpus510k")

print("  === 1. 摘要 sidecar 的字段 ===")
sample = None
for path in sorted(CORPUS.glob("510k_summary_*.json")):
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("sections"):
        sample = (path, data)
        break
if sample is None:
    print("    没有一份带 sections 的摘要")
else:
    path, data = sample
    print(f"    样例 {path.name}")
    print(f"    顶层键: {list(data)}")
    sections = data.get("sections") or {}
    print(f"    sections 键（前 12）: {list(sections)[:12]}")

print("\n  === 2. DocumentSummary 的字段 ===")
from medradar.radar.device_view import summarise_document  # noqa: E402

if sample is not None:
    ident = sample[0].stem.replace("510k_summary_", "")
    summary = summarise_document(CORPUS, ident)
    fields = [name for name in dir(summary) if not name.startswith("_")]
    print(f"    {ident} 的字段: {fields}")
    for name in fields:
        value = getattr(summary, name)
        if not callable(value) and ("date" in name.lower() or "decision" in name.lower()):
            print(f"      {name} = {value!r}")

print("\n  === 3. 专利表的列 ===")
conn = sqlite3.connect("file:/srv/medradar/reference_slim.db?mode=ro", uri=True)
for table in ("bulk_patent", "bulk_patent_assignee"):
    try:
        columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
        count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(f"    {table}: {count:,} 行 · {', '.join(columns)}")
    except sqlite3.Error as exc:
        print(f"    {table}: {exc}")
conn.close()
