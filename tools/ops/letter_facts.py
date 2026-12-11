#!/usr/bin/env python3
"""Type A facts from FDA letters: the decision date, the submission number, the trade name.

**为什么信值得单独取事实。** R102 把 53 份文档标成 `letter`：局里公开的是批准/转递函，不是摘要。信里没有段落结构，
也就没有规格数值——但它**确实写着**「何时就哪个编号、对哪台器械做了什么决定」，这是可核对的官方陈述。
抽出来就是 A 类事实（官方文件原文），而不是推断。

**这条线刻意不产出规格数值。** 信不是说明书，里面的数字（页码、电话、日期）不是器械参数；把它们算进
`spec_counts` 会把公文当规格，正是 R94 的教训。

产出表 `fda_letter_fact`：
    product_id / decision_date / submission_no / trade_name / chars / source_url / extracted_at

用法：
    python tools/ops/letter_facts.py --dry
    python tools/ops/letter_facts.py
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
MAX_BYTES = 30 * 1024 * 1024

MONTHS = ("January|February|March|April|May|June|July|August|September|October|November|December")
DATE = re.compile(rf"({MONTHS})\s+(\d{{1,2}}),\s+(\d{{4}})")
SUBMISSION = re.compile(r"\b([PK]\d{6})\b")
TRADE = re.compile(
    r"(?i)(?:trade\s*name|device\s*(?:trade\s*)?name|proprietary\s*name)\s*[:：]?\s*([^\n]{2,80})")

SCHEMA = """
CREATE TABLE IF NOT EXISTS fda_letter_fact (
    product_id    TEXT PRIMARY KEY,
    decision_date TEXT,
    submission_no TEXT,
    trade_name    TEXT,
    chars         INTEGER NOT NULL,
    source_url    TEXT,
    extracted_at  TEXT NOT NULL
)
"""


def parse(text: str, product_id: str) -> dict:
    """Pure: everything the letter states, or None where it does not say it."""
    date = DATE.search(text or "")
    number = SUBMISSION.search(text or "")
    trade = TRADE.search(text or "")
    return {
        "product_id": product_id,
        "decision_date": (f"{date.group(1)} {int(date.group(2))}, {date.group(3)}" if date else None),
        "submission_no": number.group(1) if number else None,
        "trade_name": (trade.group(1).strip(" .;:") if trade else None),
        "chars": len(text or ""),
    }


def _download(url: str, *, timeout: int = 90) -> bytes | None:
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "medradar/1.0"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_BYTES + 1)
    except Exception:  # noqa: BLE001
        return None
    return data if len(data) <= MAX_BYTES else None


def collect(reference: str) -> list[tuple[str, str]]:
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    try:
        return [(str(row[0]), str(row[1] or "")) for row in connection.execute(
            "SELECT product_id, source_url FROM fda_document WHERE text_state = 'letter'"
            " ORDER BY product_id")]
    finally:
        connection.close()


def build(reference: str, *, dry: bool = False, limit: int | None = None) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from medradar.radar import pdf

    letters = collect(reference)[:limit] if limit else collect(reference)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    rows = []
    for product_id, url in letters:
        data = _download(url)
        if not data:
            continue
        text = getattr(pdf.extract_text(data), "text", "") or ""
        if not text.strip():
            continue
        fact = parse(text, product_id)
        fact["source_url"] = url
        fact["extracted_at"] = stamp
        rows.append(fact)
    stats = {"letters": len(letters), "parsed": len(rows),
             "with_date": sum(1 for row in rows if row["decision_date"]),
             "with_trade": sum(1 for row in rows if row["trade_name"]),
             "with_number": sum(1 for row in rows if row["submission_no"])}
    if dry:
        stats["rows"] = rows
        return stats
    connection = sqlite3.connect(reference, timeout=60)
    try:
        connection.executescript(SCHEMA)
        with connection:
            for row in rows:
                connection.execute(
                    "INSERT INTO fda_letter_fact(product_id, decision_date, submission_no, trade_name,"
                    " chars, source_url, extracted_at) VALUES(?,?,?,?,?,?,?)"
                    " ON CONFLICT(product_id) DO UPDATE SET decision_date=excluded.decision_date,"
                    " submission_no=excluded.submission_no, trade_name=excluded.trade_name,"
                    " chars=excluded.chars, source_url=excluded.source_url,"
                    " extracted_at=excluded.extracted_at",
                    (row["product_id"], row["decision_date"], row["submission_no"], row["trade_name"],
                     row["chars"], row["source_url"], row["extracted_at"]))
    finally:
        connection.close()
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    stats = build(args.reference, dry=args.dry, limit=args.limit)
    rows = stats.pop("rows", [])
    if args.json:
        print(json.dumps({**stats, "rows": rows}, ensure_ascii=False, indent=2))
        return 0
    print(f"FDA 信函事实 {'（dry run）' if args.dry else ''}：{stats['parsed']}/{stats['letters']} 份解析成功")
    print(f"  有决定日期 {stats['with_date']} · 有提交编号 {stats['with_number']} · 有商品名 {stats['with_trade']}")
    for row in rows[:6]:
        print(f"    {row['product_id']}: {row['decision_date']} · {row['trade_name']}")
    print("  注：信不是说明书，这里只取官方陈述，不产出任何规格数值。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
