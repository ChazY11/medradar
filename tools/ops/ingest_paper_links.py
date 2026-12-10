"""把「论文—器械」的**标题级直接研究**关系落库，带匹配级别。

为什么需要它（ENG-234 实测）
---------------------------
* 全文命中 : 标题级 ≈ **470 : 1**（22,773 : 35）——命中数没有决策价值；
* 同一批器械里 `AGENT DCB`(23/0)、`LINQ`(562/0)、`CARESCAPE`(557/0)、`VIVID`(6,412/0)
  全是真实器械名却**标题级为零**；`VIVID` 更是常用词（"vivid"）。
* 结论：Level B 只能用**标题级**做判据，且**必须带厂商名共现**。

因此本模块只写一种关系：`match_level='title'`——论文标题里出现了该器械名，
且检索时带了厂商名。**不写 abstract / fulltext 级别**，因为那两种我们还没量过信噪比；
以后要加，就新增一个 match_level 值，绝不把不同级别合并成「N 篇」。

表结构（写在现有 `reference_slim.db`，不新建库）：

    paper_device_link(
        brand, company, paper_id, pmid, title, year,
        match_level,     -- 目前只有 'title'；将来 abstract/fulltext 另算
        source,          -- 'europepmc'
        query,           -- 实际检索式，便于复核
        fetched_at,
        PRIMARY KEY (brand, paper_id, match_level)
    )
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone

BASE = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
UA = "Mozilla/5.0 (compatible; MedRadar-device-intel/0.2)"

#: 两台之间的等待秒数。ENG-235 实测：不等待时第 4 台起 HTTPError（Europe PMC 限流）。
THROTTLE = 5.0

#: ENG-234 用过的 14 台，跨 5 家厂商。`VIVID` / `LINQ` 这类通用词留在样本里是**故意的**：
#: 它们的标题级命中为 0，正好用来检验我们不会把噪声写进库。
DEVICES = (
    ("FARAPULSE", "Boston Scientific"),
    ("WATCHMAN", "Boston Scientific"),
    ("AGENT DCB", "Boston Scientific"),
    ("POLARX", "Boston Scientific"),
    ("MICRA", "Medtronic"),
    ("LINQ", "Medtronic"),
    ("MITRACLIP", "Abbott"),
    ("AMPLATZER", "Abbott"),
    ("FREESTYLE LIBRE", "Abbott"),
    ("CARESCAPE", "GE HealthCare"),
    ("VIVID", "GE HealthCare"),
    ("AZURION", "Philips"),
    ("INTELLIVUE", "Philips"),
    ("EPIQ", "Philips"),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_device_link (
    brand        TEXT NOT NULL,
    company      TEXT NOT NULL,
    paper_id     TEXT NOT NULL,
    pmid         TEXT,
    title        TEXT NOT NULL,
    year         TEXT,
    match_level  TEXT NOT NULL DEFAULT 'title',
    source       TEXT NOT NULL DEFAULT 'europepmc',
    query        TEXT NOT NULL,
    fetched_at   TEXT NOT NULL,
    PRIMARY KEY (brand, paper_id, match_level)
);
CREATE INDEX IF NOT EXISTS idx_pdl_brand ON paper_device_link(brand, match_level);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def search(query: str, page_size: int = 100, attempts: int = 3) -> dict:
    url = f"{BASE}?" + urllib.parse.urlencode({
        "query": query, "format": "json", "pageSize": page_size, "resultType": "lite"})
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response)
        except Exception as error:
            last = error
            if attempt + 1 < attempts:
                time.sleep((2 ** attempt) + 0.5)
    raise last if last else RuntimeError("search failed")


def connect(path: str):
    connection = sqlite3.connect(path)
    connection.executescript(SCHEMA)
    connection.commit()
    return connection


def collect(brand: str, company: str, *, limit: int = 100) -> tuple[list[dict], str]:
    query = f'"{brand}" AND "{company}"'
    payload = search(query, page_size=limit)
    records = (payload.get("resultList") or {}).get("result") or []
    wanted: list[dict] = []
    for record in records:
        title = str(record.get("title") or "")
        if brand.lower() not in title.lower():
            continue                      # 只要标题级；全文命中一律不写
        wanted.append({
            "paper_id": str(record.get("id") or record.get("pmid") or ""),
            "pmid": str(record.get("pmid") or "") or None,
            "title": " ".join(title.split()),
            "year": str(record.get("pubYear") or "") or None,
        })
    return wanted, query


def store(connection, brand: str, company: str, rows: list[dict], query: str) -> int:
    written = 0
    for row in rows:
        if not row["paper_id"]:
            continue
        cursor = connection.execute(
            "INSERT OR IGNORE INTO paper_device_link"
            " (brand, company, paper_id, pmid, title, year, match_level, source, query, fetched_at)"
            " VALUES (?,?,?,?,?,?, 'title', 'europepmc', ?, ?)",
            (brand, company, row["paper_id"], row["pmid"], row["title"], row["year"],
             query, _now()))
        written += cursor.rowcount
    connection.commit()
    return written



def measure_abstracts(brand: str, company: str, *, page_size: int = 100) -> dict:
    """量「摘要里提到器械名」的信噪比——**量过才允许加 match_level='abstract'**。

    与标题级的区别要有数：若摘要级命中远多于标题级但抽样里多是「对照/参考文献提及」，
    那就和全文命中一样是噪声，不该入 level。
    """
    query = f'"{brand}" AND "{company}"'
    url = f"{BASE}?" + urllib.parse.urlencode({
        "query": query, "format": "json", "pageSize": page_size, "resultType": "core"})
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=90) as response:
        payload = json.load(response)
    records = (payload.get("resultList") or {}).get("result") or []
    title_hits = abstract_hits = 0
    sample = []
    needle = brand.lower()
    for record in records:
        title = str(record.get("title") or "")
        abstract = str(record.get("abstractText") or "")
        in_title = needle in title.lower()
        in_abstract = needle in abstract.lower()
        title_hits += 1 if in_title else 0
        if in_abstract and not in_title:
            abstract_hits += 1
            if len(sample) < 2:
                sample.append((str(record.get("id") or ""), " ".join(abstract.split())[:110]))
    return {"brand": brand, "returned": len(records), "title": title_hits,
            "abstract_only": abstract_hits, "sample": sample}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ingest_paper_links")
    parser.add_argument("--db", required=True)
    parser.add_argument("--limit", type=int, default=len(DEVICES))
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--query", default="", help="回看某台器械已入库的链接")
    parser.add_argument("--abstracts", action="store_true", help="量摘要级信噪比，不写库")
    args = parser.parse_args(argv)

    if args.query:
        connection = connect(args.db)
        rows = connection.execute(
            "SELECT year, paper_id, title FROM paper_device_link"
            " WHERE brand = ? AND match_level = 'title' ORDER BY year DESC",
            (args.query,)).fetchall()
        connection.close()
        print(f"  {args.query}: {len(rows)} 条 title 级")
        for year, paper_id, title in rows:
            print(f"    {year or '?'}  {paper_id}  {title[:88]}")
        return 0

    if args.abstracts:
        print(f"  {'器械':22s} {'返回':>5s} {'标题级':>6s} {'仅摘要级':>8s}")
        for brand, company in DEVICES[:args.limit]:
            try:
                stats = measure_abstracts(brand, company)
            except Exception as error:
                print(f"  {brand:22s} 失败 {type(error).__name__}")
                time.sleep(THROTTLE)
                continue
            print(f"  {stats['brand']:22s} {stats['returned']:>5} {stats['title']:>6} "
                  f"{stats['abstract_only']:>8}")
            for pid, snippet in stats["sample"]:
                print(f"      {pid}  {snippet}")
            time.sleep(THROTTLE)
        return 0

    connection = None if args.dry else connect(args.db)
    total = 0
    try:
        for brand, company in DEVICES[:args.limit]:
            try:
                rows, query = collect(brand, company)
            except Exception as error:
                print(f"  {brand:22s} 检索失败：{type(error).__name__}")
                continue
            written = store(connection, brand, company, rows, query) if connection else len(rows)
            time.sleep(THROTTLE)
            total += written
            print(f"  {brand:22s} 标题级 {len(rows):2d} 条 · 新入库 {written if connection else '—'}")
    finally:
        if connection is not None:
            connection.close()
    print(f"\n  合计新入库 {total} 条 title 级关系")
    return 0


if __name__ == "__main__":
    sys.exit(main())
