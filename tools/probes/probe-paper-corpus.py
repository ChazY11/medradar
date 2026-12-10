"""论文语料的真实规模，以及「品牌名撞词」有多不可靠（ENG-232 实测）。

为什么需要它
------------
多轮审计里我都在报「`paper_term` 1,812,398 行」。本轮实测：那 **1,812,398 行只对应 5,862 篇论文**，
平均每篇 309 个词——那是**词级索引的行数**，不是文档数。把行数说成论文数，正是指令 §10 禁止的虚高。

第二个实测更严重：拿 UDI 品牌名去精确匹配论文词表，得到 248,551 个 (paper, term) 命中、涉及 1,377 个品牌，
**但抽样一看全是通用词**：`absolute`、`absorbent`、`abutment`、`accessories`、`accelerator`——
它们恰好也是某台器械的品牌名。也就是说：**精确字符串匹配在这个语料上噪声压倒信号**，
不能作为「论文直接研究某台器械」的判据。

用法：
    python tools/probes/probe-paper-corpus.py --db /srv/medradar/reference_slim.db
"""

from __future__ import annotations

import argparse
import sqlite3
import sys

GENERIC_SAMPLE = (
    "absolute", "absorbent", "abutment", "abutments", "accelerator",
    "accessories", "accessory", "acclarent",
)


def corpus(db: str) -> dict[str, object]:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = connection.execute("SELECT COUNT(*) FROM paper_term").fetchone()[0]
        papers = connection.execute(
            "SELECT COUNT(DISTINCT paper_id) FROM paper_term").fetchone()[0]
        per_paper = round(rows / papers, 1) if papers else 0
        brands = connection.execute(
            "SELECT COUNT(DISTINCT lower(brand_name)) FROM udi_device"
            " WHERE brand_name IS NOT NULL AND brand_name <> ''").fetchone()[0]
        pairs, hit_papers, hit_brands = connection.execute(
            "SELECT COUNT(*), COUNT(DISTINCT p.paper_id), COUNT(DISTINCT u.b)"
            " FROM paper_term p"
            " JOIN (SELECT DISTINCT lower(brand_name) AS b FROM udi_device"
            "       WHERE length(brand_name) >= 6) u ON p.term = u.b").fetchone()
    finally:
        connection.close()
    return {
        "paper_term_rows": rows,
        "distinct_papers": papers,
        "terms_per_paper": per_paper,
        "udi_brand_names": brands,
        "brand_name_hits": pairs,
        "papers_with_a_brand_hit": hit_papers,
        "brands_with_a_hit": hit_brands,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="probe-paper-corpus")
    parser.add_argument("--db", required=True)
    args = parser.parse_args(argv)

    stats = corpus(args.db)
    print(f"  paper_term 行数        {stats['paper_term_rows']:,}")
    print(f"  **真实论文数**        {stats['distinct_papers']:,}   ← 报数只能用这个")
    print(f"  平均每篇词数          {stats['terms_per_paper']}")
    print(f"  UDI 品牌名去重        {stats['udi_brand_names']:,}")
    print(f"  品牌名精确命中 (paper,term)  {stats['brand_name_hits']:,}")
    print(f"    涉及论文            {stats['papers_with_a_brand_hit']:,}")
    print(f"    涉及品牌            {stats['brands_with_a_hit']:,}")
    print()
    print("  注意：命中数看着很大，但抽样全是通用词（" + "、".join(GENERIC_SAMPLE[:5]) + "）。")
    print("  精确字符串匹配在这个语料上噪声压倒信号，不能当「论文研究该器械」的判据。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
