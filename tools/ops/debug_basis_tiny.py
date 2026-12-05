#!/usr/bin/env python3
"""用最小库跑一次 audit，打印 verdict 与各组项数，定位 /code 为什么没产出检查项。"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, "tools")
import basis_check  # noqa: E402

import tempfile
tmp = Path(tempfile.mkdtemp(prefix="dbg_basis_"))
tmp.mkdir(exist_ok=True)
db = tmp / "store.db"
if db.exists():
    db.unlink()
conn = sqlite3.connect(db)
conn.executescript("""
    CREATE TABLE udi_company (labeler_duns TEXT, company_name TEXT, device_count INTEGER);
    CREATE TABLE bulk_patent_assignee (patent_id TEXT, organization TEXT);
    CREATE TABLE trial (nct_id TEXT, query_key TEXT, title TEXT, lead_sponsor TEXT);
    CREATE TABLE trial_query_total (query_key TEXT PRIMARY KEY, reported INTEGER, fetched INTEGER);
    CREATE TABLE udi_premarket (submission_number TEXT, labeler_duns TEXT);
    CREATE TABLE maude_code_scope (company_key TEXT, events INTEGER);
    CREATE TABLE maude_failure_index (product_code TEXT, model_norm TEXT, brand_norm TEXT, event_type TEXT, date_received TEXT);
    CREATE TABLE udi_device (device_key TEXT, di TEXT, product_codes TEXT, company_name TEXT);
    INSERT INTO udi_company VALUES ('1','MEDTRONIC, INC.',10);
    INSERT INTO udi_device VALUES ('k1','D1','["FPA"]','ACME');
    INSERT INTO udi_device VALUES ('k2','D2','["FPA"]','ACME');
    INSERT INTO udi_device VALUES ('k3','D3','["FPA"]','BETA');
""")
conn.commit()
conn.close()

os.environ["MEDRADAR_BASIS_CACHE"] = str(tmp / "cache.json")
pages = {"/code?code=FPA": "这个码下有 3 台器械，来自 2 家公司；FPA 的失效记录 0 条"}
result = basis_check.audit("http://127.0.0.1:9", str(db), pages=pages)
print("  verdict:", result["verdict"], "· reason:", result.get("reason"))
from collections import Counter
print("  组:", dict(Counter(str(item.get("group")) for item in result["checks"])))
print("  合计:", len(result["checks"]))
for item in result["checks"]:
    if item["group"] == "/code?code=FPA":
        print("   ", item)
