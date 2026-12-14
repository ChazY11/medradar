#!/usr/bin/env python3
"""PMA SSED 参数提取：把「PMA 没有参数通道」这件事变成一个可量的数。

**为什么这条路走起来很别扭，以及为什么还要走。** 510(k) 那一侧，`tools/spec_counts.py` 读的是
`corpus510k/510k_summary_*.json` 的**全文**，51,572 台里 47.4% 能抽到带单位数值（平均 9.5 条）。
PMA 这一侧的正文存在 `reference_slim.db` 的 `fda_document` / `fda_document_section`，而段落是
**主节点按 1,200 字截断后同步过来的 `snippet`**——不是全文。

所以本工具算出来的数**是下界**，而且很可能远低于下界：带单位的数值常常落在设备描述的中后段，
截断正好切掉它。实测 2026-12-11（11 份 PMA SSED）：

    P120003 1 段 9 条 · P160055 2 段 4 条 · P200020 2 段 3 条 · P230035 6 段 1 条
    其余 7 份 0 条                    合计 17 条 / 11 台

对照 510(k) 的 9.5 条/台，这个数说明的不是「PMA 没有参数」，而是**同步格式决定了上限**。
把这条记录下来的价值在于：它把「参数提取为什么对 PMA 一片空白」从一句猜测变成了一个可复现的测量，
并且指出真正的修法在主节点（同步全文，或同步更长片段），而不是在 tc 上再调一次抽取规则。

用法：
    python tools/ops/spec_counts_pma.py --reference /srv/medradar/reference_slim.db \\
        --db /srv/medradar/data/radar/radar.db --dry
    python tools/ops/spec_counts_pma.py --reference /srv/medradar/reference_slim.db \\
        --db /srv/medradar/data/radar/radar.db
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
DEFAULT_DB = "/srv/medradar/data/radar/radar.db"


def collect(reference: str) -> dict[str, dict[str, str]]:
    """`{product_id: {section_name: snippet}}` for every archived PMA SSED."""
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            # 抽取读 ody（完整段落体），老行没有 body 时回落到 snippet——**上限不再是抽取的边界**。
            "SELECT d.product_id AS product, s.section_name AS name,"
            " COALESCE(s.body, s.snippet) AS snippet"
            " FROM fda_document_section s JOIN fda_document d ON d.document_id = s.document_id"
            " WHERE d.submission_kind = 'pma_ssed' AND s.snippet IS NOT NULL").fetchall()
    finally:
        connection.close()
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        out.setdefault(row["product"], {})[row["name"]] = row["snippet"]
    # 归档了但没抽到段落的主体也要有一行（sections=0, specs=0）。实测 2026-12-11：142 份文档里有 27 个主体
    # 没有任何段落，于是 spec_counts 里没有它们的行，research._specs_section 落到「没有行」分支并输出
    # 「这份 PMA 的 SSED 没有归档在本库」——**对那 27 份是假话**，文档明明在库里。
    # 有一行 0 才说得出「归档了、但截断后的段落里没有带单位的数值」。
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    try:
        archived = [row[0] for row in connection.execute(
            "SELECT DISTINCT product_id FROM fda_document"
            " WHERE submission_kind='pma_ssed' AND product_id IS NOT NULL")]
    finally:
        connection.close()
    for product in archived:
        out.setdefault(str(product), {})
    return out


def build(reference: str, db: str, *, dry: bool = False, verbose: bool = False) -> dict[str, int]:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from medradar.radar.specs import specs_from_sections

    products = collect(reference)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    stats = {"products": len(products), "with_specs": 0, "specs": 0, "rejected": 0, "written": 0}
    computed: list[tuple[str, int, int, int]] = []
    for product, sections in sorted(products.items()):
        result = specs_from_sections(product, sections)
        count = len(result.parameters)
        stats["specs"] += count
        stats["rejected"] += result.rejected
        if count:
            stats["with_specs"] += 1
        computed.append((product, len(sections), count, result.rejected))
        if verbose:
            print(f"  {product}: sections={len(sections)} specs={count} rejected={result.rejected}")

    if dry:
        return stats

    connection = sqlite3.connect(db, timeout=30)
    try:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS spec_counts ("
            " identifier TEXT PRIMARY KEY, sections INTEGER NOT NULL, specs INTEGER NOT NULL,"
            " rejected INTEGER NOT NULL, computed_at TEXT NOT NULL, file_mtime REAL NOT NULL DEFAULT 0)")
        with connection:
            # 第 364 轮：**清掉不再归档的 P 行**。实测 6 行（P140019/P980040/P990004/P990019/P990040/P990075）
            # 是 2026-12-11 的遗留，它们的产品在 fda_document 里 0 行——留着会让研究报告说
            # 「从 0 段已归档段落抽到 0 条规格」，而事实是这份文档已不在库里。
            try:
                existing = [r[0] for r in connection.execute(
                    "SELECT identifier FROM spec_counts WHERE identifier LIKE 'P%'")]
                stale = [ident for ident in existing if ident not in products]
                for ident in stale:
                    connection.execute("DELETE FROM spec_counts WHERE identifier = ?", (ident,))
                stats["pruned"] = len(stale)
            except Exception:  # noqa: BLE001 - pruning must not stop the rebuild
                stats["pruned"] = 0
            for product, sections, count, rejected in computed:
                # `file_mtime = 0` on purpose: this row is not derived from a corpus file, so the 510(k) tool's
                # "recompute when the file is newer" rule must never skip or duplicate it.
                connection.execute(
                    "INSERT INTO spec_counts(identifier, sections, specs, rejected, computed_at, file_mtime)"
                    " VALUES(?,?,?,?,?,0)"
                    " ON CONFLICT(identifier) DO UPDATE SET sections=excluded.sections,"
                    " specs=excluded.specs, rejected=excluded.rejected, computed_at=excluded.computed_at",
                    (product, sections, count, rejected, stamp))
                stats["written"] += 1
    finally:
        connection.close()
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    stats = build(args.reference, args.db, dry=args.dry, verbose=args.verbose)
    if args.json:
        import json

        print(json.dumps(stats, indent=2))
    else:
        print(f"PMA SSED：{stats['products']} 台 · 有参数 {stats['with_specs']} 台 · "
              f"参数 {stats['specs']} 条 · 丢弃 {stats['rejected']} 条 · 写入 {stats['written']} 行"
              f"（读完整段落体 body，老行回落到 1,200 字 snippet）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
