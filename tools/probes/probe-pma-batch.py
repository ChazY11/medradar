"""批量测量：从 pma_approval 里随机取真实 P 号，尝试拿到官方 SSED 正文。

目的只产出一个数字：**官方技术文件获取成功率**（指令 §10 的核心指标之一）。
不美化、不跳过失败：每个 P 号的结果都打印，失败就记失败原因。

用法（在 tc 上跑）：
    python tools/probes/probe-pma-batch.py --db /srv/medradar/reference_slim.db --limit 20
    python tools/probes/probe-pma-batch.py --db … --limit 20 --store   # 成功的同时写库
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import urllib.error
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar import fda_documents as store  # noqa: E402
from tools.ops.ingest_fda_document import fetch, pdf_text  # noqa: E402

#: FDA 的 SSED 文件按「P + 年份后两位」分目录：P230035 → pdf23/P230035B.pdf。
#: 同一份提交可能有 B/A/无后缀三种卷标，全试一遍；都 404 就是没有公开正文。
SUFFIXES = ("B", "A", "")


def candidate_urls(pma_number: str) -> list[str]:
    digits = pma_number[1:]
    if len(digits) < 4:
        return []
    year = digits[:2]
    return [f"https://www.accessdata.fda.gov/cdrh_docs/pdf{year}/{pma_number}{suffix}.pdf"
            for suffix in SUFFIXES]


def sample_numbers(db: str, limit: int) -> list[tuple[str, str]]:
    """取决策日期最新的 P 号（新近的提交更可能有公开 SSED）。"""
    # ENG-228：**按 P 号的基础提交年份抽样**，不按 decision_date。
    # 旧口径（max(decision_date) >= 2015）选出来的是「老 P 号 + 近年补充」——
    # 实测 P030036 有 161 条记录、最新决策 2026-11-20，但它 2005 年提交，
    # 电子版 SSED 从来不存在，于是分母被 404 撑大，那个 65% 标签是错的。
    # P 号第 2–3 位是提交年份后两位，这里只取 P16 及以后。
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    rows = connection.execute(
        "SELECT pma_number, COALESCE(trade_name,'') FROM pma_approval"
        " WHERE pma_number LIKE 'P%'"
        "   AND CAST(substr(pma_number, 2, 2) AS INTEGER) BETWEEN 16 AND 30"
        " GROUP BY pma_number ORDER BY MAX(decision_date) DESC LIMIT ?",
        (int(limit),),
    ).fetchall()
    connection.close()
    return [(str(row[0]), str(row[1])) for row in rows]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="probe-pma-batch")
    parser.add_argument("--db", required=True)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--store", action="store_true")
    args = parser.parse_args(argv)

    numbers = sample_numbers(args.db, args.limit)
    print(f"  样本 {len(numbers)} 个 P 号（基础提交年份 P16–P30，按决策日期倒序）")
    print(f"  {'PMA':10s} {'状态':10s} {'字节':>10s} {'字符':>8s} {'段落':>4s}  说明")
    fetched = with_text = with_sections = 0
    connection = store.connect(args.db) if args.store else None
    try:
        for number, trade in numbers:
            note = ""
            data = None
            for url in candidate_urls(number):
                try:
                    data = fetch(url)
                    note = url.rsplit("/", 1)[-1]
                    break
                except urllib.error.HTTPError as error:
                    note = f"HTTP {error.code}"
                except (urllib.error.URLError, TimeoutError) as error:
                    note = type(error).__name__
            if data is None:
                print(f"  {number:10s} {'no-doc':10s} {'—':>10s} {'—':>8s} {'—':>4s}  {note}")
                continue
            fetched += 1
            text, pages = pdf_text(data)
            sections = store.find_sections(text)
            if text.strip():
                with_text += 1
            if sections:
                with_sections += 1
            print(f"  {number:10s} {'ok' if sections else 'text-only':10s} {len(data):>10,} "
                  f"{len(text):>8,} {len(sections):>4d}  {note} · {trade[:26]}")
            if connection is not None:
                document = store.Document(
                    product_id=number, submission_kind="pma_ssed", source_url=
                    f"https://www.accessdata.fda.gov/cdrh_docs/pdf{number[1:3]}/{note}",
                    sha256=store.digest(data), bytes=len(data), pages=pages,
                    text_chars=len(text), text_state="extracted" if text.strip() else "empty",
                    title=trade or number, fetched_at=store._now(),
                    licence_note="FDA 公开文件（accessdata.fda.gov），仅作事实引用",
                )
                document_id = store.store_document(connection, document)
                store.store_sections(connection, document_id, sections)
    finally:
        if connection is not None:
            connection.close()

    total = len(numbers)
    print()
    print(f"  尝试 {total} · 拿到文件 {fetched} ({fetched/total*100:.0f}%) · "
          f"抽出正文 {with_text} ({with_text/total*100:.0f}%) · "
          f"切出段落 {with_sections} ({with_sections/total*100:.0f}%)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
