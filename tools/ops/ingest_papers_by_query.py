#!/usr/bin/env python3
"""按主题把论文采进来：语料选错了主题，补摘要救不回召回。

第 332 轮的实测结论：

    paper_meta 5,943 篇，用 `--title-like ultrasonic/stapler/"vessel seal"` 只匹配到 7 篇，
    取到 5 篇摘要 —— 这 5,943 篇大多是远程监护、化学参考区间之类的通用医学文献，
    与超声刀/血管闭合/吻合器的**器械工程**关系很弱。所以 `burst pressure`、`thermal spread`
    在论文线为 0，不是我查错了列，也不是没摘要，而是**库里没有这类论文**。

本工具反过来做：给定工程主题，去 Europe PMC **主动检索**，把命中的论文（含摘要）写进库。
写入与 `backfill_paper_abstracts.py` 同一套表，幂等：已有的论文不重复插，摘要按 paper_id 覆盖。

用法（服务器上）：

    python tools/ops/ingest_papers_by_query.py --query "ultrasonic surgical" --limit 60 --dry-run
    python tools/ops/ingest_papers_by_query.py --query "ultrasonic surgical" --query "vessel sealing" --limit 60 --json
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REFERENCE_DB = os.environ.get("MEDRADAR_REFERENCE_DB", "/srv/medradar/reference_slim.db")
EUROPE_PMC = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

#: 与 backfill 工具同一档节奏：接口实测每次请求 20 s 量级，别并发打穿。
MIN_INTERVAL = 0.35

SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_meta (
    paper_id TEXT PRIMARY KEY, title TEXT, journal TEXT, published_at TEXT
);
CREATE TABLE IF NOT EXISTS paper_abstract (
    paper_id TEXT PRIMARY KEY, abstract TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'europepmc', fetched_at TEXT NOT NULL
)
"""


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def search(query: str, limit: int, retries: int = 2) -> list[dict[str, str]]:
    """一次检索返回最多 `limit` 条（Europe PMC 单页上限 100）。失败返回空列表，不抛。"""
    params = urllib.parse.urlencode({
        "query": query,
        "resultType": "core",
        "format": "json",
        "pageSize": str(max(1, min(100, limit))),
    })
    request = urllib.request.Request(f"{EUROPE_PMC}?{params}",
                                     headers={"User-Agent": "MedRadar/1.0 (topic ingest)"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8", "replace"))
            out: list[dict[str, str]] = []
            for item in (payload.get("resultList") or {}).get("result") or []:
                pmcid = str(item.get("pmcid") or "")
                title = str(item.get("title") or "").strip()
                if not pmcid or not title:
                    continue
                out.append({
                    "paper_id": pmcid,
                    "title": title,
                    "journal": str(item.get("journalTitle") or "").strip(),
                    "published_at": str(item.get("firstPublicationDate") or "").strip(),
                    "abstract": str(item.get("abstractText") or "").strip(),
                })
            return out
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt == retries:
                return []
            time.sleep(2.0 * (attempt + 1))
    return []


def store(conn: sqlite3.Connection, rows: list[dict[str, str]]) -> tuple[int, int]:
    """写入。返回 (新增论文数, 新增摘要数)。已存在的论文不覆盖标题（那是导入器的表）。"""
    new_papers = new_abstracts = 0
    for row in rows:
        # 写入边界也要校验：过滤只放在 search() 里的话，任何别的调用方都能写进一条没有主键的记录。
        if not str(row.get("paper_id") or "").strip():
            continue
        cur = conn.execute(
            "INSERT INTO paper_meta (paper_id, title, journal, published_at)"
            " VALUES (?, ?, ?, ?) ON CONFLICT(paper_id) DO NOTHING",
            (row["paper_id"], row["title"], row["journal"], row["published_at"]))
        new_papers += cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        if row["abstract"]:
            cur = conn.execute(
                "INSERT INTO paper_abstract (paper_id, abstract, source, fetched_at)"
                " VALUES (?, ?, 'europepmc', ?)"
                " ON CONFLICT(paper_id) DO UPDATE SET abstract=excluded.abstract,"
                " fetched_at=excluded.fetched_at",
                (row["paper_id"], row["abstract"], _now()))
            new_abstracts += 1 if cur.rowcount and cur.rowcount > 0 else 0
    conn.commit()
    return new_papers, new_abstracts


def coverage(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        "papers": int(conn.execute("SELECT count(*) FROM paper_meta").fetchone()[0]),
        "abstracts": int(conn.execute("SELECT count(*) FROM paper_abstract").fetchone()[0]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest papers by topic query from Europe PMC")
    parser.add_argument("--db", default=REFERENCE_DB)
    parser.add_argument("--query", action="append", required=True, help="Europe PMC 检索式（可重复）")
    parser.add_argument("--limit", type=int, default=50, help="每个检索式最多几条（默认 50，上限 100）")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if not Path(args.db).exists():
        print(f"  reference 库不存在：{args.db}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(args.db)
    try:
        conn.executescript(SCHEMA)
        before = coverage(conn)
        report = []
        for query in args.query:
            rows = search(query, args.limit)
            if args.dry_run:
                print(f"  [{query}] 命中 {len(rows)} 条（未写入）")
                for row in rows[:3]:
                    print(f"    {row['paper_id']} · {row['title'][:70]}")
                report.append({"query": query, "found": len(rows), "stored": 0, "abstracts": 0})
                continue
            papers, abstracts = store(conn, rows)
            print(f"  [{query}] 命中 {len(rows)} · 新增论文 {papers} · 写入摘要 {abstracts}", flush=True)
            report.append({"query": query, "found": len(rows), "stored": papers, "abstracts": abstracts})
            time.sleep(MIN_INTERVAL)
        after = coverage(conn)
        summary = {"queries": report, "before": before, "after": after, "at": _now()}
        if args.json:
            print(json.dumps(summary, ensure_ascii=False, indent=2))
        else:
            print(f"  papers {before['papers']:,} → {after['papers']:,} · "
                  f"abstracts {before['abstracts']:,} → {after['abstracts']:,}")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
