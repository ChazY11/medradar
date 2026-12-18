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
import html
import json
import re
import os
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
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


def _plain(value: object) -> str:
    """Decode entities, strip real HTML tags/zero-width and collapse whitespace."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return " ".join(text.split())


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def search(query: str, limit: int, retries: int = 2) -> tuple[list[dict[str, str]], str]:
    """一次检索返回 (清单, 状态)。

    状态是 `ok` 或失败原因——**空结果与请求失败必须分开**：
    实测 `resultType=core` 对 "vessel sealing" 返回 http=200 但响应体 0 字节（命中 2,608 条），
    旧代码把这种情况打印成「命中 0」，于是整个主题被静默丢掉。
    清单用 `resultType=lite`（实测正常返回），摘要另外按 PMCID 批量取。
    """
    _throttle()
    params = urllib.parse.urlencode({
        "query": query,
        "resultType": "lite",
        "format": "json",
        "pageSize": str(max(1, min(100, limit))),
    })
    request = urllib.request.Request(f"{EUROPE_PMC}?{params}",
                                     headers={"User-Agent": "MedRadar/1.0 (topic ingest)"})
    last_reason = "no attempt"
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = response.read()
            if not raw.strip():
                # 200 + 空响应体：既不是「没有结果」，也不是可解析的失败。必须报出来。
                last_reason = "empty response body (http 200)"
                time.sleep(2.0 * (attempt + 1))
                continue
            payload = json.loads(raw.decode("utf-8", "replace"))
            out: list[dict[str, str]] = []
            for item in (payload.get("resultList") or {}).get("result") or []:
                pmcid = str(item.get("pmcid") or "")
                title = _plain(item.get("title") or "")
                if not pmcid or not title:
                    continue
                out.append({
                    "paper_id": pmcid,
                    "title": title,
                    "journal": _plain(item.get("journalTitle") or ""),
                    "published_at": str(item.get("firstPublicationDate") or "").strip(),
                    "abstract": "",          # 摘要由第二阶段按 PMCID 批量取
                })
            if not out and int(payload.get("hitCount") or 0) > 0:
                last_reason = f"hitCount={payload.get('hitCount')} but no parsable records"
                continue
            return out, "ok"
        except (urllib.error.URLError, TimeoutError, ValueError) as error:
            last_reason = f"{type(error).__name__}: {str(error)[:80]}"
            if attempt == retries:
                break
            time.sleep(2.0 * (attempt + 1))
    return [], last_reason


#: 全局节流：并发 worker 共享同一个时钟，避免 N 个线程把请求速率乘成 N 倍。
_THROTTLE_LOCK = threading.Lock()
_LAST_CALL = [0.0]


def _throttle() -> None:
    with _THROTTLE_LOCK:
        gap = time.monotonic() - _LAST_CALL[0]
        if gap < MIN_INTERVAL:
            time.sleep(MIN_INTERVAL - gap)
        _LAST_CALL[0] = time.monotonic()


def list_topic(query: str, limit: int) -> dict[str, object]:
    """阶段 A：只取清单（一次请求）。**不碰数据库**。"""
    rows, status = search(query, limit)
    return {"query": query, "rows": rows, "status": status}


def abstract_batches(rows: list[dict[str, str]]) -> list[list[str]]:
    """阶段 B 的任务清单：每个主题切成一串 10 个 PMCID 的批次（实测 10 个一批才稳定）。"""
    wanted = [row["paper_id"] for row in rows]
    return [wanted[start:start + 10] for start in range(0, len(wanted), 10)]


def merge_abstracts(rows: list[dict[str, str]], batches: list[list[str]],
                    results: list[dict[str, str]]) -> int:
    """把阶段 B 的结果填回清单，返回取到摘要的条数。"""
    got: dict[str, str] = {}
    for one in results:
        got.update(one)
    for row in rows:
        if row["paper_id"] in got:
            row["abstract"] = got[row["paper_id"]]
    return len(got)


def store(conn: sqlite3.Connection, rows: list[dict[str, str]]) -> tuple[int, int]:
    """写入。返回 (新增论文数, 新增摘要数)。已存在的论文不覆盖标题（那是导入器的表）。"""
    new_papers = new_abstracts = 0
    for row in rows:
        # 写入边界也要校验：过滤只放在 search() 里的话，任何别的调用方都能写进一条没有主键的记录。
        if not str(row.get("paper_id") or "").strip():
            continue
        title = _plain(row.get("title") or "")
        journal = _plain(row.get("journal") or "")
        abstract = _plain(row.get("abstract") or "")
        cur = conn.execute(
            "INSERT INTO paper_meta (paper_id, title, journal, published_at)"
            " VALUES (?, ?, ?, ?) ON CONFLICT(paper_id) DO NOTHING",
            (row["paper_id"], title, journal, row["published_at"]))
        new_papers += cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
        if abstract:
            cur = conn.execute(
                "INSERT INTO paper_abstract (paper_id, abstract, source, fetched_at)"
                " VALUES (?, ?, 'europepmc', ?)"
                " ON CONFLICT(paper_id) DO UPDATE SET abstract=excluded.abstract,"
                " fetched_at=excluded.fetched_at",
                (row["paper_id"], abstract, _now()))
            new_abstracts += 1 if cur.rowcount and cur.rowcount > 0 else 0
    conn.commit()
    return new_papers, new_abstracts


def fetch_batch_verified(pmc_ids: list[str], retries: int = 2) -> dict[str, str]:
    """按 PMCID 批量取摘要，空则二分（沿用 backfill 工具实测过的规则）。

    实测：同一批 37 个 id 一次问 → hitCount 0；拆到 10 个以内 → 正常返回。
    所以这里固定 10 个一批，空批次再拆半，拆到单个仍空才算「没有摘要」。
    """
    if not pmc_ids:
        return {}
    _throttle()
    query = " OR ".join(f"PMCID:{one}" for one in pmc_ids)
    params = urllib.parse.urlencode({"query": query, "resultType": "core", "format": "json",
                                     "pageSize": str(len(pmc_ids))})
    request = urllib.request.Request(f"{EUROPE_PMC}?{params}",
                                     headers={"User-Agent": "MedRadar/1.0 (abstract fetch)"})
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                raw = response.read()
            if not raw.strip():
                time.sleep(2.0 * (attempt + 1))
                continue
            payload = json.loads(raw.decode("utf-8", "replace"))
            out = {}
            for item in (payload.get("resultList") or {}).get("result") or []:
                key = str(item.get("pmcid") or "")
                body = _plain(item.get("abstractText") or "")
                if key and body:
                    out[key] = body
            if out or len(pmc_ids) == 1:
                return out
            middle = len(pmc_ids) // 2
            return {**fetch_batch_verified(pmc_ids[:middle], retries),
                    **fetch_batch_verified(pmc_ids[middle:], retries)}
        except (urllib.error.URLError, TimeoutError, ValueError):
            if attempt == retries:
                return {}
            time.sleep(2.0 * (attempt + 1))
    return {}


def plan_families(path: str) -> dict[str, dict[str, object]]:
    """计划里的家族表（`families` 段）。给 `--families` 校验与选择用。"""
    import json as _json

    plan = _json.loads(Path(path).read_text(encoding="utf-8"))
    families = plan.get("families") if isinstance(plan, dict) else None
    return families if isinstance(families, dict) else {}


def load_plan(path: str, families: tuple[str, ...] = ()) -> list[str]:
    """读检索计划。支持两种形状：

    * `{"families": {"<name>": {"label": ..., "queries": [...]}}}` —— 仓库里的 CORPUS_QUERIES.json；
    * `["query", ...]` —— 临时计划。

    去重按**完全相同**的字符串：`"vessel sealing" AND x` 与 `"vessel sealing" AND X` 是两条，
    因为 Europe PMC 不是大小写无关的（宁可多问一次，也不要悄悄合并两条不同的意图）。
    """
    import json as _json

    raw = Path(path).read_text(encoding="utf-8")
    plan = _json.loads(raw)
    queries: list[str] = []
    if isinstance(plan, list):
        queries = [str(item) for item in plan]
    elif isinstance(plan, dict):
        groups = plan.get("families") or {}
        wanted = set(families)
        known = set(groups) if isinstance(groups, dict) else set()
        if wanted:
            unknown = wanted - known
            if unknown:
                # 家族名打错时不能静默跑 0 条——列出可选值
                raise SystemExit(f"未知家族 {sorted(unknown)}；可选：{sorted(known)}")
        if isinstance(groups, dict):
            for name, group in groups.items():
                if wanted and name not in wanted:
                    continue
                if isinstance(group, dict):
                    queries.extend(str(item) for item in (group.get("queries") or []))
        queries.extend(str(item) for item in (plan.get("queries") or []))
    else:
        raise SystemExit(f"检索计划格式不认识：{path}")
    seen: set[str] = set()
    ordered: list[str] = []
    for query in queries:
        cleaned = " ".join(query.split())
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    if not ordered:
        raise SystemExit(f"检索计划里没有 query：{path}")
    return ordered


def coverage(conn: sqlite3.Connection) -> dict[str, int]:
    return {
        "papers": int(conn.execute("SELECT count(*) FROM paper_meta").fetchone()[0]),
        "abstracts": int(conn.execute("SELECT count(*) FROM paper_abstract").fetchone()[0]),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ingest papers by topic query from Europe PMC")
    parser.add_argument("--db", default=REFERENCE_DB)
    parser.add_argument("--query", action="append", default=[], help="Europe PMC 检索式（可重复）")
    parser.add_argument("--families", default="",
                        help="只跑计划里的这些家族（逗号分隔），例如 ultrasonic_shears,vessel_sealing")
    parser.add_argument("--queries-file", default="",
                        help="检索计划 JSON（仓库里是 docs/radar/CORPUS_QUERIES.json）；可与 --query 并用")
    parser.add_argument("--limit", type=int, default=50, help="每个检索式最多几条（默认 50，上限 100）")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--concurrency", type=int, default=1,
                        help="同时抓几个主题（默认 1；网络等待是瓶颈，SQL 不是）")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    planned = list(args.query or [])
    if args.queries_file:
        families = tuple(item.strip() for item in (args.families or "").split(",") if item.strip())
        planned.extend(load_plan(args.queries_file, families))
    planned = list(dict.fromkeys(" ".join(item.split()) for item in planned if item.strip()))
    if not planned:
        print("  没有检索式：用 --query 或 --queries-file", file=sys.stderr)
        return 2
    args.query = planned

    if not Path(args.db).exists():
        print(f"  reference 库不存在：{args.db}", file=sys.stderr)
        return 2

    conn = sqlite3.connect(args.db)
    try:
        conn.executescript(SCHEMA)
        before = coverage(conn)
        report = []
        def _record(result: dict[str, object], *, dry_run: bool) -> None:
            """主线程统一写库：并发只发生在网络侧，SQLite 只有一条写���径。"""
            query = str(result["query"])
            status = str(result["status"])
            rows = list(result["rows"])  # type: ignore[arg-type]
            if status != "ok":
                print(f"  [{query}] **请求失败**：{status}", flush=True)
                report.append({"query": query, "found": 0, "stored": 0, "abstracts": 0,
                               "status": status})
                return
            if dry_run:
                print(f"  [{query}] 命中 {len(rows)} 条（未写入）")
                for row in rows[:3]:
                    print(f"    {row['paper_id']} · {row['title'][:70]}")
                report.append({"query": query, "found": len(rows), "stored": 0, "abstracts": 0,
                               "status": status})
                return
            papers, abstracts = store(conn, rows)
            print(f"  [{query}] 命中 {len(rows)} · 摘要取到 {result['filled']} · "
                  f"新增论文 {papers} · 写入摘要 {abstracts}", flush=True)
            report.append({"query": query, "found": len(rows), "stored": papers,
                           "abstracts": abstracts, "status": status})

        workers = max(1, min(8, args.concurrency))
        print(f"  并发 {workers} 路（全局限速 {MIN_INTERVAL}s/请求，写入仍在主线程）", flush=True)

        # 阶段 A：每个主题一次清单请求（主题间并行）
        if workers == 1:
            listed = [list_topic(query, args.limit) for query in args.query]
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                listed = list(pool.map(lambda q: list_topic(q, args.limit), args.query))

        # 阶段 B：把**所有主题**的摘要批次摊平到同一个池子。
        # 主题级与批次级不共享嵌套关系——worker 不会等子任务，池子不会自锁。
        plan: list[tuple[int, list[str]]] = []
        for index, item in enumerate(listed):
            if item["status"] == "ok" and not args.dry_run:
                for batch in abstract_batches(item["rows"]):  # type: ignore[arg-type]
                    plan.append((index, batch))
        pooled: dict[int, list[dict[str, str]]] = {index: [] for index in range(len(listed))}
        if plan:
            print(f"  摘要批次共 {len(plan)} 个，摊平到 {workers} 路", flush=True)
            if workers == 1:
                for index, batch in plan:
                    pooled[index].append(fetch_batch_verified(batch))
            else:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [(index, pool.submit(fetch_batch_verified, batch)) for index, batch in plan]
                    for index, future in futures:
                        pooled[index].append(future.result())

        # 阶段 C：主线程逐主题写库
        for index, item in enumerate(listed):
            if item["status"] != "ok":
                _record({"query": item["query"], "rows": [], "status": item["status"], "filled": 0},
                        dry_run=args.dry_run)
                continue
            filled = merge_abstracts(item["rows"], abstract_batches(item["rows"]),  # type: ignore[arg-type]
                                     pooled.get(index, []))
            _record({"query": item["query"], "rows": item["rows"], "status": "ok", "filled": filled},
                    dry_run=args.dry_run)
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
