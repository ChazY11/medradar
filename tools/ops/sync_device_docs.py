"""把主力节点抓到的官方文件段落搬进生产库：`export` / `import` 两个方向。

为什么需要它（分工背景）
----------------------
2026-12-10 用户定下分工：**新大机（12 核 / 952G）当主力**做抓取与抽取，**tc 降级为前端**。
但抓取发生在主力机上、库在 tc 上，中间必须有一步可复核的搬运，否则「主力」只是换了个地方跑脚本。

格式选 JSONL 而不是拷库文件：一次增量只有几十行，拷 1.2GB 的库既慢又危险
（拷到一半切换就是半个库）。JSONL 每行一条、可 grep、可 diff、可回滚。

两条硬约束
----------
1. **只有 title/证据等级来自原文**：搬运不重算、不改写任何字段，导入端只做幂等写入；
2. **幂等**：主键冲突即覆盖（同一份文件重复搬运不会翻倍），导入前不删旧行（可回滚）。

用法：
    # 主力机：把某个提交编号的文件与段落导出
    python tools/ops/sync_device_docs.py export --db /home/medradar/work/device_docs.db \\
        --product P230035 --out /home/medradar/work/P230035.jsonl

    # 生产机：导入（先 --dry 看行数）
    python tools/ops/sync_device_docs.py import --db /srv/medradar/reference_slim.db \\
        --in P230035.jsonl --dry
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from typing import Any

# 与 `medradar/radar/fda_documents.py` 的真实 schema 一致：
# 文件按 `document_id` 主键，段落按 `document_id` 外键指向它——**段落没有 product_id**。
#
# ENG-259 事故：第一版把 `document_id` 一起搬了，而它是**主机本地的自增键**。
# 生产库里 id=1/2/3 属于 K263827 / P120003 等既有文件，`INSERT OR REPLACE` 撞上主键后
# 触发 `ON DELETE CASCADE` 连带删掉它们的段落——15 个文件掉到 13，另有 10 条孤儿段落。
# 所以：**业务键是 (product_id, submission_kind, source_url)，不是自增 id。**
DOC_COLUMNS = ("product_id", "submission_kind", "source_url", "sha256", "bytes",
               "pages", "text_chars", "text_state", "title", "fetched_at", "licence_note")
SECTION_COLUMNS = ("section_name", "heading_text", "char_start", "char_end", "snippet")


def _rows(connection: sqlite3.Connection, sql: str, params: tuple) -> list[dict[str, Any]]:
    cursor = connection.execute(sql, params)
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row)) for row in cursor.fetchall()]


def export(db: str, product: str) -> list[dict[str, Any]]:
    """导出某个 product_id 的文件行与段落行，保持原值不加工。"""
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        documents = _rows(connection,
                          "SELECT " + ",".join(DOC_COLUMNS) + " FROM fda_document WHERE product_id = ?",
                          (product,))
        sections = _rows(
            connection,
            "SELECT " + ",".join("s." + column for column in SECTION_COLUMNS)
            + " FROM fda_document_section s JOIN fda_document d"
              " ON d.document_id = s.document_id WHERE d.product_id = ?", (product,))
    finally:
        connection.close()
    out: list[dict[str, Any]] = [{"kind": "document", **row} for row in documents]
    out.extend({"kind": "section", **row} for row in sections)
    return out


def import_lines(db: str, lines: list[dict[str, Any]], *, apply: bool) -> dict[str, int]:
    """幂等写入。`apply=False` 只统计。**不删除任何既有行**，所以失败可回滚。"""
    documents = [row for row in lines if row.get("kind") == "document"]
    sections = [row for row in lines if row.get("kind") == "section"]
    stats = {"documents": len(documents), "sections": len(sections), "written_documents": 0,
             "written_sections": 0}
    if not apply:
        return stats
    connection = sqlite3.connect(db)
    try:
        with connection:
            for row in documents:
                found = connection.execute(
                    "SELECT document_id FROM fda_document"
                    " WHERE product_id = ? AND submission_kind = ? AND source_url = ?",
                    (row.get("product_id"), row.get("submission_kind"), row.get("source_url"))
                ).fetchone()
                if found:
                    document_id = int(found[0])
                    connection.execute(
                        "UPDATE fda_document SET sha256=?, bytes=?, pages=?, text_chars=?,"
                        " text_state=?, title=?, fetched_at=?, licence_note=?"
                        " WHERE document_id = ?",
                        (row.get("sha256"), row.get("bytes"), row.get("pages"),
                         row.get("text_chars"), row.get("text_state"), row.get("title"),
                         row.get("fetched_at"), row.get("licence_note"), document_id))
                else:
                    cursor = connection.execute(
                        "INSERT INTO fda_document (" + ",".join(DOC_COLUMNS) + ")"
                        " VALUES (" + ",".join("?" * len(DOC_COLUMNS)) + ")",
                        tuple(row.get(column) for column in DOC_COLUMNS))
                    document_id = int(cursor.lastrowid)
                stats["written_documents"] += 1
                # 段落按 (document_id, section_name) 幂等：先删该文件既有段落再插入，
                # 这样重跑不会翻倍，也不会残留上一次的多余段。
                connection.execute("DELETE FROM fda_document_section WHERE document_id = ?",
                                   (document_id,))
                for section in sections:
                    connection.execute(
                        "INSERT INTO fda_document_section (document_id," + ",".join(SECTION_COLUMNS) + ")"
                        " VALUES (" + ",".join("?" * (len(SECTION_COLUMNS) + 1)) + ")",
                        (document_id, *(section.get(column) for column in SECTION_COLUMNS)))
                    stats["written_sections"] += 1
    finally:
        connection.close()
    return stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="sync_device_docs")
    sub = parser.add_subparsers(dest="command", required=True)

    out = sub.add_parser("export", help="从库导出 JSONL")
    out.add_argument("--db", required=True)
    out.add_argument("--product", required=True)
    out.add_argument("--out", required=True)

    into = sub.add_parser("import", help="把 JSONL 导入库（幂等）")
    into.add_argument("--db", required=True)
    into.add_argument("--in", dest="source", required=True)
    into.add_argument("--dry", action="store_true")

    args = parser.parse_args(argv)

    if args.command == "export":
        rows = export(args.db, args.product)
        with open(args.out, "w", encoding="utf-8") as handle:
            for row in rows:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        kinds = {"document": 0, "section": 0}
        for row in rows:
            kinds[row["kind"]] = kinds.get(row["kind"], 0) + 1
        print(f"  导出 {args.product}: 文件 {kinds['document']} 行 · 段落 {kinds['section']} 行 → {args.out}")
        return 0

    lines = []
    with open(args.source, encoding="utf-8") as handle:
        for text in handle:
            text = text.strip()
            if text:
                lines.append(json.loads(text))
    stats = import_lines(args.db, lines, apply=not args.dry)
    prefix = "（dry）" if args.dry else ""
    print(f"  {prefix}文件 {stats['documents']} 行 · 段落 {stats['sections']} 行"
          f" · 实写入 文件 {stats['written_documents']} / 段落 {stats['written_sections']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
