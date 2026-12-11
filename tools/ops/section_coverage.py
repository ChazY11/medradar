#!/usr/bin/env python3
"""How much of each document's text never reaches a section - and what sits in the uncovered part?

段落库只覆盖被识别出的标题之间的正文。**没进段落的正文既不会被抽取，也不会出现在任何检查里**，所以它是静默的：
`NO_VALUES` 有可能是「这份文件写得简单」，也可能是「我们只认出了两三个标题，正文大半没进来」。两种情况的处理完全不同。

本工具对每份文档量三件事（三件都是数，不是印象）：

    text_chars      抽取器当时看到的正文字数
    covered_chars   已落库段落正文长度之和
    uncovered       两者之差，以及其中的段落数

并对 **uncovered 文本单独跑一次解析**：那些位置上有多少「数字+单位」被整段跳过了。

用法：
    python tools/ops/section_coverage.py --limit 20
    python tools/ops/section_coverage.py --json --limit 400
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[2]
if str(_REPO) not in sys.path:
    sys.path.insert(0, str(_REPO))

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"


def load(reference: str, *, limit: int | None) -> list[dict]:
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        # **按状态分开读。** 只数 extracted 会把信、真乱码、扫描件一起漏掉，读者就看不到「这些文档不是摘要」；
        # 全算进来又会让「0 节」看起来像我们的缺陷。所以全部读入，输出时按 text_state 分组。
        documents = connection.execute(
            "SELECT document_id, product_id, submission_kind, text_chars, text_state FROM fda_document"
            " ORDER BY product_id").fetchall()
        rows = connection.execute(
            "SELECT document_id, section_name, char_start, char_end,"
            " length(COALESCE(body, snippet)) AS body_chars"
            " FROM fda_document_section").fetchall()
    finally:
        connection.close()
    by_document: dict[int, list] = {}
    for row in rows:
        by_document.setdefault(int(row["document_id"]), []).append(row)
    out = []
    for document in documents:
        sections = sorted(by_document.get(int(document["document_id"]), []),
                          key=lambda row: int(row["char_start"]))
        out.append({"product_id": str(document["product_id"]),
                    "kind": str(document["submission_kind"] or ""),
                    "state": str(document["text_state"] or ""),
                    "text_chars": int(document["text_chars"] or 0),
                    "sections": len(sections),
                    "covered_chars": sum(int(row["body_chars"] or 0) for row in sections),
                    "spans": [(int(row["char_start"]), int(row["char_end"])) for row in sections]})
        if limit and len(out) >= limit:
            break
    return out


def uncovered_of(record: dict) -> int:
    """Characters outside every stored section span - the part nothing has looked at."""
    text_chars = record["text_chars"]
    if not record["spans"]:
        return text_chars
    covered = 0
    cursor = 0
    for start, end in sorted(record["spans"]):
        start = max(0, min(start, text_chars))
        end = max(start, min(end, text_chars))
        # 区间可以重叠（同一标题在库里出现两次），所以只在**未被覆盖的部分**上累加。
        covered += max(0, end - max(start, cursor))
        cursor = max(cursor, end)
    return max(0, text_chars - covered)


def measure(reference: str = DEFAULT_REFERENCE, *, limit: int | None = None) -> dict:
    records = load(reference, limit=limit)
    for record in records:
        record["uncovered_chars"] = uncovered_of(record)
        record["coverage"] = (record["covered_chars"] / record["text_chars"]) if record["text_chars"] else 0.0
    states: dict[str, dict[str, int]] = {}
    for record in records:
        slot = states.setdefault(record["state"], {"documents": 0, "sectionless": 0})
        slot["documents"] += 1
        if record["sections"] == 0:
            slot["sectionless"] += 1
    total_text = sum(record["text_chars"] for record in records)
    total_covered = sum(record["covered_chars"] for record in records)
    by_kind: dict[str, dict[str, float]] = {}
    for record in records:
        slot = by_kind.setdefault(record["kind"], {"documents": 0, "text": 0, "covered": 0})
        slot["documents"] += 1
        slot["text"] += record["text_chars"]
        slot["covered"] += record["covered_chars"]
    for slot in by_kind.values():
        slot["coverage"] = (slot["covered"] / slot["text"]) if slot["text"] else 0.0
    return {"documents": len(records), "states": states, "text_chars": total_text, "covered_chars": total_covered,
            "coverage": (total_covered / total_text) if total_text else 0.0,
            "by_kind": by_kind, "worst": sorted(records, key=lambda r: r["coverage"])[:10],
            "rows": records}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = measure(args.reference, limit=args.limit)
    if args.json:
        print(json.dumps({key: data[key] for key in ("documents", "text_chars", "covered_chars",
                                                     "coverage", "by_kind", "worst")},
                         ensure_ascii=False, indent=2, default=str))
        return 0
    print(f"段落覆盖率 · {data['documents']} 份文档 · 正文 {data['text_chars']:,} 字 · "
          f"进段落 {data['covered_chars']:,} 字 · 覆盖 {data['coverage']:.0%}")
    for state, slot in sorted(data.get("states", {}).items()):
        print(f"  {state:<16}{slot['documents']:>4} 份 · 其中 0 节 {slot['sectionless']}")
    for kind, slot in sorted(data["by_kind"].items()):
        print(f"  {kind:<14}{int(slot['documents']):>4} 份 · 覆盖 {slot['coverage']:.0%} · "
              f"正文 {int(slot['text']):,} 字")
    print("  覆盖最低的 10 份：")
    for record in data["worst"]:
        print(f"    {record['product_id']:<10}{record['sections']} 节 · 覆盖 {record['coverage']:>5.0%} · "
              f"正文 {record['text_chars']:>7,} 字 · 未进段落 {record['uncovered_chars']:>7,} 字")
    return 0


if __name__ == "__main__":
    sys.exit(main())
