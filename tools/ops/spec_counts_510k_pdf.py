#!/usr/bin/env python3
"""Fill `spec_counts` for 510(k) subjects from the archived summary PDFs - **additively**.

**为什么必须「只补不覆盖」。** `spec_counts` 的 K 行来自另一条车道（`tools/spec_counts.py` 读
`corpus510k/510k_summary_*.json` 的**全文**，实测 51,572 台里 47.4% 有值、平均 9.5 条/台）。本工具读的是
**我们新采的 PDF 段落**，两者质量不同：PDF 段落更短、更碎。所以规则写死：

    **只在现有行 specs == 0（或没有行）时写入**；已有数值的行一律不动。

否则一次补采就会把 9.5 条/台的既有结果换成更少的数——那是回退，不是补齐。

实测 2026-12-12：154 个主体有新采 PDF，其中 **38 个**能抽出数值（约 25%），其余 PDF 段落里没有带单位的数值。

用法：
    python tools/ops/spec_counts_510k_pdf.py --dry
    python tools/ops/spec_counts_510k_pdf.py
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from medradar.radar.specs import specs_from_sections  # noqa: E402

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"


def collect(reference: str) -> dict[str, dict[str, str]]:
    """`{product_id: {section_name: body}}` for archived 510(k) summaries."""
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT d.product_id AS product, s.section_name AS name,"
            " COALESCE(s.body, s.snippet) AS body"
            " FROM fda_document_section s JOIN fda_document d ON d.document_id = s.document_id"
            " WHERE d.submission_kind = '510k_summary' AND (s.body IS NOT NULL OR s.snippet IS NOT NULL)"
        ).fetchall()
    finally:
        connection.close()
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        out.setdefault(str(row["product"]), {})[str(row["name"])] = str(row["body"] or "")
    return out


def existing_specs(radar: str) -> dict[str, int]:
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    try:
        return {str(identifier): int(specs or 0) for identifier, specs in
                connection.execute("SELECT identifier, specs FROM spec_counts")}
    finally:
        connection.close()


def build(reference: str, radar: str, *, dry: bool = False) -> dict:
    products = collect(reference)
    have = existing_specs(radar)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    stats = {"documents": len(products), "would_write": 0, "with_values": 0,
             "skipped_existing_values": 0, "values": 0}
    rows: list[tuple[str, int, int, int]] = []
    for product, sections in sorted(products.items()):
        if have.get(product, 0) > 0:
            # **已有数值的行不动**：那是全文车道算出来的 9.5 条/台，不该被 PDF 段落覆盖。
            stats["skipped_existing_values"] += 1
            continue
        result = specs_from_sections(product, sections)
        count = len(result.parameters)
        # rejected 是**计数**（int），不是列表。实测 2026-12-11：第一版用 len() 取它，于是每一份都在这里
        # TypeError——判据写成什么样，取决于它到底是什么类型。
        rejected = int(getattr(result, "rejected", 0) or 0)
        rows.append((product, len(sections), count, rejected))
        stats["would_write"] += 1
        stats["values"] += count
        if count:
            stats["with_values"] += 1
    stats["rows"] = rows
    if dry:
        return stats
    connection = sqlite3.connect(radar, timeout=60)
    try:
        with connection:
            for product, sections, count, rejected in rows:
                connection.execute(
                    "INSERT INTO spec_counts(identifier, sections, specs, rejected, computed_at, file_mtime)"
                    " VALUES(?,?,?,?,?,0)"
                    " ON CONFLICT(identifier) DO UPDATE SET sections=excluded.sections,"
                    " specs=excluded.specs, rejected=excluded.rejected, computed_at=excluded.computed_at"
                    " WHERE spec_counts.specs = 0",
                    (product, sections, count, rejected, stamp))
    finally:
        connection.close()
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    stats = build(args.reference, args.radar, dry=args.dry)
    rows = stats.pop("rows", [])
    if args.json:
        print(json.dumps({**stats, "rows": rows}, ensure_ascii=False, indent=2))
        return 0
    print(f"510(k) PDF → spec_counts {'（dry run）' if args.dry else ''}")
    print(f"  已归档 510(k) 摘要：{stats['documents']} 份")
    print(f"  跳过（已有数值，不覆盖）：{stats['skipped_existing_values']}")
    print(f"  写入/将写入：{stats['would_write']} 行 · 其中有值 {stats['with_values']} · 数值 {stats['values']} 条")
    for product, sections, count, rejected in rows[:8]:
        print(f"    {product}: {sections} 节 → {count} 条（丢弃 {rejected}）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
