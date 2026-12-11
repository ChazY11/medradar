#!/usr/bin/env python3
"""把「每份 510(k) 摘要抽出多少条规格」落成一张小表，供页面与检查互相对照。

为什么要有这张表：器械页的「规格条目」是**实时**从摘要正文抽的（specs_from_sections）。如果检查器也调同一个函数，
那只是自己核自己。落成表之后，页面（实时、按设备聚合）与表（夜间批量、按文档记录）是两条不同的执行路径：
抽取规则变了、页面漏了某个 K 号、或聚合写错，都会在这里显形。

用法：
    python tools/spec_counts.py --db /srv/medradar/data/radar/radar.db --corpus /srv/medradar/intel/corpus510k
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

DEFAULT_CORPUS = "/srv/medradar/intel/corpus510k"
DEFAULT_DB = "/srv/medradar/data/radar/radar.db"


def code_fingerprint() -> str:
    """抽取规则的指纹（`specs.py` + `device_view.py` 的内容哈希）。

    第 271 轮实测（生产库）：`spec_counts` 里的 `K221358 = 7`、`K233065 = 36`，
    而**当前代码**算出来是 `3` 和 `0`；页面用的是当前代码，所以页面 3 是对的、表 7 是旧的。
    于是 basis_check 报「页面 3 · 库 7」——**页面没错，错在拿一张旧规则产出的表去当基准**。

    时间戳回答不了「这张表是谁算的」。所以把代码指纹写进表里：指纹不同，就不比对。
    """
    import hashlib
    from pathlib import Path as _Path

    base = _Path(__file__).resolve().parents[1] / "medradar" / "radar"
    digest = hashlib.sha256()
    for name in ("specs.py", "device_view.py"):
        path = base / name
        digest.update(name.encode("utf-8"))
        digest.update(path.read_bytes() if path.is_file() else b"")
    return digest.hexdigest()[:16]


def build(db: str, corpus: str, *, limit: int | None = None, verbose: bool = False,
          force: bool = False) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from medradar.radar.device_view import summarise_document
    from medradar.radar.specs import specs_from_sections

    root = Path(corpus)
    files = sorted(root.glob("510k_summary_*.json"))
    if limit:
        files = files[:limit]

    conn = sqlite3.connect(db)
    # 第 271 轮实测：站点在跑时（WAL、别的连接在写）这个工具会直接
    # `sqlite3.OperationalError: database is locked`——全量算了 342 秒，最后写指纹那一步失败，
    # 于是**什么都没落库**。忙碌时要等，而不是立刻放弃。
    conn.execute("PRAGMA busy_timeout = 30000")
    conn.execute("""CREATE TABLE IF NOT EXISTS spec_counts_meta (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )""")
    conn.execute("""CREATE TABLE IF NOT EXISTS spec_counts (
        identifier TEXT PRIMARY KEY,
        sections INTEGER NOT NULL,
        specs INTEGER NOT NULL,
        rejected INTEGER NOT NULL,
        computed_at TEXT NOT NULL,
        file_mtime REAL NOT NULL DEFAULT 0
    )""")
    started = time.perf_counter()
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    # 迁移：第一版表是 5 列（没有 file_mtime）。缺列就补上，补完默认 0 → 视作全部过期，重算一次，之后走增量。
    columns = {row[1] for row in conn.execute("PRAGMA table_info(spec_counts)")}
    if "file_mtime" not in columns:
        with conn:
            conn.execute("ALTER TABLE spec_counts ADD COLUMN file_mtime REAL NOT NULL DEFAULT 0")
        print("  已补 file_mtime 列（旧表升级，本次会全量重算一次）")

    # 增量：sidecar 没变就不重抽。全量一次 132 s（实测），而语料每晚只新增几十份。
    # 第 271 轮：只按 mtime 做增量不够——**抽取规则变了，旧行必须重算**。
    # 实测：写完新指纹却仍按 mtime 跳过 51,469 份，于是「指纹=新、数据=旧」，比之前更糟
    # （basis_check 会因指纹相同而不跳过，然后比到旧数）。规则指纹变了 → 全量重算。
    previous_fp = conn.execute(
        "SELECT value FROM spec_counts_meta WHERE key = 'code_fingerprint'").fetchone()
    current_fp = code_fingerprint()
    # `--force` 是为了修一类增量永远纠正不了的行：**旧代码写进去、而文件 mtime 从此没变**。
    # 实测（第 271 轮）：K221358 表里 7、当前代码算 3，mtime 未变 ⇒ 增量永远跳过它。
    force_all = force or not previous_fp or previous_fp[0] != current_fp
    if force_all:
        print("  抽取规则指纹变了（或首次记录），本次全量重算")
        known: dict[str, float] = {}
    else:
        known = {row[0]: row[1] for row in conn.execute("SELECT identifier, file_mtime FROM spec_counts")}
    rows: list[tuple[str, int, int, int, str, float]] = []
    with_payload = 0
    skipped = 0
    for path in files:
        ident = path.stem.replace("510k_summary_", "")
        mtime = path.stat().st_mtime
        if known.get(ident) == mtime:
            skipped += 1
            continue
        summary = summarise_document(root, ident)
        sections = getattr(summary, "sections", {}) or {}
        found = specs_from_sections(ident, sections).to_dict() if sections else {}
        count = int(found.get("count") or 0)
        rejected = int(found.get("rejected_implausible") or 0)
        if sections:
            with_payload += 1
        rows.append((ident, len(sections), count, rejected, stamp, mtime))
        if verbose and count:
            print(f"    {ident}: 章节 {len(sections)} · 规格 {count} · 拒绝 {rejected}")

    with conn:
        conn.execute("INSERT OR REPLACE INTO spec_counts_meta (key, value) VALUES ('code_fingerprint', ?)",
                     (current_fp,))
        conn.executemany("INSERT OR REPLACE INTO spec_counts VALUES (?,?,?,?,?,?)", rows)
    # 汇总一律从表里取：本次全跳过时 `rows` 是空的，用它在汇总里印 0 会让人以为语料空了。
    total_specs, total_docs = conn.execute(
        "SELECT COALESCE(SUM(specs), 0), COUNT(*) FROM spec_counts").fetchone()
    conn.close()
    elapsed = time.perf_counter() - started
    return {"files": len(files), "recomputed": len(rows), "skipped": skipped,
            "with_sections": with_payload, "specs": int(total_specs or 0), "documents": int(total_docs or 0),
            "seconds": round(elapsed, 1), "at": stamp}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="spec_counts")
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--corpus", default=DEFAULT_CORPUS)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--force", action="store_true",
                        help="忽略 mtime 增量，全量重算（修旧代码写进去的行）")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)

    result = build(args.db, args.corpus, limit=args.limit, verbose=args.verbose, force=args.force)
    print(f"  {result['files']:,} 份摘要 · 本次重算 {result['recomputed']:,} · 跳过未变 {result['skipped']:,} · "
          f"本次有章节的 {result['with_sections']:,} 份 · 表内共 {result['documents']:,} 份 / "
          f"{result['specs']:,} 条规格 · {result['seconds']} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
