#!/usr/bin/env python3
"""What does `技术参数 absent` actually mean for each dossier? One re-runnable answer.

`absent` 曾经是一个**混装的桶**：它同时装着「这台器械的段落里没有带单位的数值」和「这类提交我们从来没采过」。
R90 量出 195 个里有 150 个属于后者（K 号、510(k) 车道空着）。这一轮把它变成一条可复跑的命令：
**逐个主体判定「档案状态 × 文档状态 × 数值状态」的组合，并给出唯一的结论标签**。

判定顺序（不可调换，否则标签会说错话）：

    1. 档案 present            -> RENDERED（已经渲染出数值）
    2. 有值但档案不是 present   -> STALE（程序问题：重跑即可）
    3. 没有归档文档             -> NO_DOCUMENT（采集缺口）
    4. 有文档但零值             -> NO_VALUES（语料回答：确实没有带单位的数值）
    5. 其余                     -> OTHER（需要人看）

用法：
    python tools/ops/spec_section_census.py
    python tools/ops/spec_section_census.py --json
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"

RENDERED = "RENDERED"
STALE = "STALE"
NO_DOCUMENT = "NO_DOCUMENT"
NO_VALUES = "NO_VALUES"
OTHER = "OTHER"
#: **有文档，但文档本身不是摘要。** R102 把它们拆成了 `letter` / `garbled_encoding` 两个 `text_state`；
#: 若普查只把 `extracted` 算作「有文档」，这 58 份就会在报告里变成「我们没有文档」——**口径变严被读成退步**。
LETTER_ONLY = "LETTER_ONLY"
UNREADABLE_DOC = "UNREADABLE_DOC"


def classify(*, section_status: str | None, has_document: bool, has_values: bool,
             document_state: str | None = None) -> str:
    """One dossier, one label. Order matters: a stale dossier is a process bug, not a corpus gap.

    `document_state` is the `fda_document.text_state` we hold (when any). It separates three facts that used to share
    `NO_DOCUMENT`:

    * we hold nothing                              -> NO_DOCUMENT（采集缺口）
    * we hold a letter                             -> LETTER_ONLY（局里只发了信）
    * we hold a file the extractor cannot read     -> UNREADABLE_DOC（可读性缺口）
    """
    if section_status == "present":
        return RENDERED
    if has_values:
        return STALE
    if not has_document:
        return NO_DOCUMENT
    if document_state == "letter":
        return LETTER_ONLY
    if document_state in ("garbled_encoding", "needs_ocr", "needs_extractor"):
        return UNREADABLE_DOC
    return NO_VALUES


def family(subject: str) -> str:
    head = str(subject or "")[:1].upper()
    return "PMA" if head == "P" else ("510(k)" if head == "K" else "OTHER")


def census(radar: str = DEFAULT_RADAR, reference: str = DEFAULT_REFERENCE) -> dict:
    latest: dict[str, str | None] = {}
    connection = sqlite3.connect(f"file:{radar}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        for row in connection.execute("SELECT subject, sections FROM research_report ORDER BY generated_at"):
            status = None
            for section in json.loads(row["sections"] or "[]"):
                if section.get("title") == "技术参数":
                    status = section.get("status")
            latest[str(row["subject"])] = status
        values = {str(identifier) for identifier, specs in
                  connection.execute("SELECT identifier, specs FROM spec_counts") if int(specs or 0) > 0}
    finally:
        connection.close()
    # 读**每个主体的最新状态**，而不是只挑 `extracted`：只挑一种状态会让「有文档但读不出结构」被算成没有文档。
    states: dict[str, str] = {}
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    try:
        for product, state in connection.execute(
                "SELECT product_id, text_state FROM fda_document WHERE product_id IS NOT NULL"
                " ORDER BY document_id"):
            states[str(product)] = str(state or "")
    finally:
        connection.close()
    documents = {product for product, state in states.items() if state == "extracted"}

    buckets: dict[str, dict[str, int]] = {}
    for subject, status in latest.items():
        label = classify(section_status=status, has_document=subject in states,
                         has_values=subject in values, document_state=states.get(subject))
        family_key = family(subject)
        buckets.setdefault(family_key, {}).setdefault(label, 0)
        buckets[family_key][label] += 1
    totals: dict[str, int] = {}
    for labels in buckets.values():
        for label, count in labels.items():
            totals[label] = totals.get(label, 0) + count
    return {"subjects": len(latest), "by_family": buckets, "totals": totals,
            "documents": len(documents), "with_values": len(values)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    data = census(args.radar, args.reference)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0
    print(f"技术参数 口径普查 · {data['subjects']} 份档案 · 已归档文档 {data['documents']} 份 · "
          f"有值主体 {data['with_values']}")
    labels = (RENDERED, STALE, NO_DOCUMENT, LETTER_ONLY, UNREADABLE_DOC, NO_VALUES, OTHER)
    print(f"  {'族':<8}" + "".join(f"{label:>13}" for label in labels))
    for family_key in sorted(data["by_family"]):
        row = data["by_family"][family_key]
        print(f"  {family_key:<8}" + "".join(f"{row.get(label, 0):>13}" for label in labels))
    print(f"  {'合计':<8}" + "".join(f"{data['totals'].get(label, 0):>13}" for label in labels))
    print("\n  标签含义：RENDERED 已渲染 · STALE 有值但没重跑（程序）· "
          "NO_DOCUMENT 一份都没采到（采集）· LETTER_ONLY 只采到信（发布事实）·\n"
          "             UNREADABLE_DOC 文档读不出结构（可读性）· NO_VALUES 有文档但零值（语料回答）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
