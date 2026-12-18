#!/usr/bin/env python3
"""补论文摘要：让「爆破压」「热扩散」这类工程术语第一次真的能搜到内容。

第 331 轮实测把问题定位清楚了：论文线为 0 **不是查错了列，是我们没有摘要**。

    paper_meta  5,943 行 · title / journal / published_at   ← 没有摘要列
    trial      12,294 行 · 没有简要说明列
    bulk_patent  1,047 行 · 有标题，但只有 1,047 条

`paper_meta.paper_id` 是 PMC 号（实测 2,000 条样本 100% 形如 `PMC10002348`），
而 Europe PMC 的 REST 接口可以按 `PMC_ID` 直接取 `abstractText` —— 公开、无需 key。

用法（服务器上）：

    python tools/ops/backfill_paper_abstracts.py --limit 200 --dry-run
    python tools/ops/backfill_paper_abstracts.py --limit 200 --json

写进 `reference_slim.db` 的新表 `paper_abstract`（不动 `paper_meta`：那是导入器的表，
下游可能按列号读它）。重复运行是幂等的：已取到的不会重复取，除非 --refetch。
"""
from __future__ import annotations

import argparse
import html
import json
import re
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

#: 同一台机器上别把人家接口打穿；Europe PMC 的公开建议是每秒不超过 ~10 次，这里取三分之一。
MIN_INTERVAL = 0.35

SCHEMA = """
CREATE TABLE IF NOT EXISTS paper_abstract (
    paper_id    TEXT PRIMARY KEY,
    abstract    TEXT NOT NULL,
    source      TEXT NOT NULL DEFAULT 'europepmc',
    fetched_at  TEXT NOT NULL
)
"""


def _plain(value: object) -> str:
    """Decode entities, strip real HTML tags/zero-width and collapse whitespace."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return " ".join(text.split())


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_batch(pmc_ids: list[str], retries: int = 2) -> dict[str, str]:
    """一次取一批：返回 {paper_id: abstract}。没摘要的不出现在返回值里（不编造、不用标题顶替）。

    实测（服务器，2026-12-13）：单条查询 25 s 超时（http=000），而 `OR` 批量查询 23 s 就返回全部记录。
    开销是**每次请求**的，不是每篇的——所以批量是能不能覆盖完 5,943 篇的分水岭。
    """
    if not pmc_ids:
        return {}
    query = urllib.parse.urlencode({
        "query": " OR ".join(f"PMCID:{one}" for one in pmc_ids),
        "resultType": "core",
        "format": "json",
        "pageSize": str(max(1, min(1000, len(pmc_ids)))),
    })
    request = urllib.request.Request(f"{EUROPE_PMC}?{query}",
                                     headers={"User-Agent": "MedRadar/1.0 (abstract backfill)"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8", "replace"))
            out: dict[str, str] = {}
            for item in (payload.get("resultList") or {}).get("result") or []:
                key = str(item.get("pmcid") or "")
                body = _plain(item.get("abstractText") or "")
                if key and body:
                    out[key] = body
            return out
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt == retries:
                return {}
            time.sleep(2.0 * (attempt + 1))
    return {}


def fetch_batch_verified(pmc_ids: list[str], retries: int = 2) -> dict[str, str]:
    """批量取，**空结果先二分**再判定「没有摘要」。

    实测（服务器 2026-12-13，同一批 37 个 id）：1 个 → hitCount 1；10 个 → 10；**37 个 → 0**。
    查询过长时接口静默返回 0，与「这些论文没有摘要」无法区分。所以空批次要拆半重问，
    拆到单个仍然为空，才算真的没有。
    """
    if not pmc_ids:
        return {}
    got = fetch_batch(pmc_ids, retries=retries)
    if got or len(pmc_ids) == 1:
        return got
    # 空 → 拆半重问（先记录这次空，避免误判为��没有摘要」）
    middle = len(pmc_ids) // 2
    left = fetch_batch_verified(pmc_ids[:middle], retries=retries)
    right = fetch_batch_verified(pmc_ids[middle:], retries=retries)
    return {**left, **right}


def fetch_abstract(pmc_id: str, retries: int = 2) -> str | None:
    """按 PMC 号取摘要。取不到就返回 None——**不编造**，也不把标题当摘要。"""
    query = urllib.parse.urlencode({
        # 字段名是 PMCID，不是 PMC_ID：后者实测 hitCount=0（`PMC_ID:PMC10002348` → 0，
        # 而 `PMCID:PMC10002348` → 1 且带 abstractText）。写错字段会静默返回「没有摘要」。
        "query": f"PMCID:{pmc_id}",
        "resultType": "core",
        "format": "json",
        "pageSize": "1",
    })
    request = urllib.request.Request(f"{EUROPE_PMC}?{query}",
                                     headers={"User-Agent": "MedRadar/1.0 (abstract backfill)"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                payload = json.loads(response.read().decode("utf-8", "replace"))
            results = (payload.get("resultList") or {}).get("result") or []
            if not results:
                return None
            text = _plain(results[0].get("abstractText") or "")
            return text or None
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt == retries:
                return None
            time.sleep(1.5 * (attempt + 1))
    return None


def pending(conn: sqlite3.Connection, limit: int, refetch: bool,
            title_like: tuple[str, ...] = ()) -> list[str]:
    """待取清单。给了 `title_like` 就只取标题匹配的论文——**覆盖率不等于召回**：

    第 332 轮实测，508 篇摘要按 PMC 号顺序取，`burst pressure` 几乎没动；
    而标题里写着 ultrasonic / seal / stapl 的论文才是这几条检索真正需要的语料。
    """
    where = ["1 = 1"]
    params: list[object] = []
    if title_like:
        where.append("(" + " OR ".join(["m.title LIKE ?"] * len(title_like)) + ")")
        params.extend(title_like)
    if not refetch:
        where.append("a.paper_id IS NULL")
    sql = ("SELECT m.paper_id FROM paper_meta m"
           " LEFT JOIN paper_abstract a ON a.paper_id = m.paper_id"
           " WHERE " + " AND ".join(where) +
           " ORDER BY m.paper_id LIMIT ?")
    return [str(row[0]) for row in conn.execute(sql, (*params, limit))]


def coverage(conn: sqlite3.Connection) -> dict[str, int]:
    total = int(conn.execute("SELECT count(*) FROM paper_meta").fetchone()[0])
    have = int(conn.execute("SELECT count(*) FROM paper_abstract").fetchone()[0])
    return {"papers": total, "abstracts": have}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Backfill paper abstracts from Europe PMC")
    parser.add_argument("--db", default=REFERENCE_DB)
    parser.add_argument("--limit", type=int, default=100, help="本次最多取几篇（默认 100）")
    parser.add_argument("--dry-run", action="store_true", help="只列出会取哪些，不联网")
    parser.add_argument("--refetch", action="store_true", help="已有摘要的也重取")
    parser.add_argument("--title-like", action="append", default=[],
                        metavar="WORD",
                        help="只补标题含该词的论文（可重复）。用来先补相关语料，而不是按 PMC 号扫全库")
    parser.add_argument("--batch", type=int, default=10,
                        help="每次请求取几篇（默认 50；实测开销按请求算，不是按篇算）")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    if not Path(args.db).exists():
        print(f"  reference 库不存在：{args.db}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(args.db)
    try:
        conn.execute(SCHEMA)
        conn.commit()
        ids = pending(conn, args.limit, args.refetch,
                      tuple(f"%{word}%" for word in (args.title_like or ())))
        before = coverage(conn)
        if args.dry_run:
            print(f"  待取 {len(ids)} 篇 · 现有摘要 {before['abstracts']:,}/{before['papers']:,}")
            for one in ids[:10]:
                print(f"    {one}")
            return 0

        fetched = missing = 0
        for start in range(0, len(ids), max(1, args.batch)):
            chunk = ids[start:start + max(1, args.batch)]
            got = fetch_batch_verified(chunk)
            for pmc in chunk:
                body = got.get(pmc)
                if not body:
                    missing += 1
                    continue
                conn.execute(
                    "INSERT INTO paper_abstract (paper_id, abstract, source, fetched_at)"
                    " VALUES (?, ?, 'europepmc', ?)"
                    " ON CONFLICT(paper_id) DO UPDATE SET abstract=excluded.abstract,"
                    " fetched_at=excluded.fetched_at",
                    (pmc, _plain(body), _now()))
                fetched += 1
            conn.commit()
            print(f"    …{min(start + len(chunk), len(ids))}/{len(ids)} 取到 {fetched}"
                  f"（本批 {len(chunk)} 篇，返回 {len(got)}）", flush=True)
            time.sleep(MIN_INTERVAL)
        after = coverage(conn)
        # 第 332 轮修：批量循环里已经没有 `failed` 这个计数器，报告行却还在引��它——
        # 表现是「取完了、库也写进去了，然后脚本在最后一行崩掉」，很容易被误读成抓取失败。
        report = {"requested": len(ids), "fetched": fetched, "no_abstract": missing,
                  "coverage": after, "at": _now()}
        if args.json:
            print(json.dumps(report, ensure_ascii=False, indent=2))
        else:
            print(f"  取到 {fetched} 篇 · 无摘要 {missing} 篇 · 覆盖 "
                  f"{after['abstracts']:,}/{after['papers']:,}")
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
