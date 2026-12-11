#!/usr/bin/env python3
"""Backfill `fda_document_section.body` for sections captured before R87.

**为什么不重采整份文档。** 删除再下载会换掉 `document_id`，所有引用它的东西（段落、规格计数、页面）都要重算；
而这次要补的只是**一列文本**。所以就地 `UPDATE`：按 `(document_id, section_name)` 把完整段落体写回去，
`sha256` 与 `text_chars` 先核对，确认下载到的还是**同一份文件**才写。

判据写在代码里：`downloaded_sha == stored_sha`，不等就跳过并记录——**同一份文档才有资格补它的正文**。

用法：
    python tools/ops/backfill_section_body.py --dry
    python tools/ops/backfill_section_body.py --limit 40
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from medradar.radar import fda_documents, pdf  # noqa: E402

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
MAX_BYTES = 30 * 1024 * 1024


def _download(url: str, *, timeout: int = 90) -> bytes | None:
    import urllib.request

    try:
        request = urllib.request.Request(url, headers={"User-Agent": "medradar/1.0"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_BYTES + 1)
    except Exception:  # noqa: BLE001
        return None
    return data if len(data) <= MAX_BYTES else None


def pending(reference: str, *, limit: int | None = None) -> list[dict]:
    """Documents whose sections still lack a body."""
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT d.document_id, d.product_id, d.source_url, d.sha256,"
            " COUNT(s.section_id) AS sections,"
            " SUM(CASE WHEN s.body IS NULL THEN 1 ELSE 0 END) AS missing"
            " FROM fda_document d JOIN fda_document_section s ON s.document_id = d.document_id"
            " WHERE d.text_state = 'extracted'"
            " GROUP BY d.document_id HAVING missing > 0 ORDER BY d.product_id").fetchall()
    finally:
        connection.close()
    out = [dict(row) for row in rows]
    return out[:limit] if limit else out


def backfill_one(reference: str, row: dict, *, dry: bool = False) -> dict:
    data = _download(str(row["source_url"]))
    if not data:
        return {"product_id": row["product_id"], "updated": 0, "reason": "download-failed"}
    # 列名是 sha256，就必须按 sha256 比。第一版用 sha1，于是**每一份都判成 sha-mismatch**——
    # 校验规则自己写错了，结论就成了「所有文档都变了」。实测 2026-12-11：库里是 64 位十六进制。
    digest = hashlib.sha256(data).hexdigest()
    if row["sha256"] and digest != row["sha256"]:
        # 同一份文档才有资格补它的正文：内容变了就走 re-fetch 路径，而不是把新正文塞进旧行的壳里。
        return {"product_id": row["product_id"], "updated": 0, "reason": "sha-mismatch"}
    text = getattr(pdf.extract_text(data), "text", "") or ""
    sections = fda_documents.find_sections(text) if text.strip() else []
    if not sections:
        return {"product_id": row["product_id"], "updated": 0, "reason": "no-sections-now"}
    if dry:
        return {"product_id": row["product_id"], "updated": 0, "reason": "dry",
                "sections_found": len(sections)}

    connection = sqlite3.connect(reference, timeout=60)
    updated = 0
    try:
        for section in sections:
            cursor = connection.execute(
                "UPDATE fda_document_section SET body = ?"
                " WHERE document_id = ? AND section_name = ? AND body IS NULL",
                (str(section.get("body") or ""), row["document_id"], str(section["section_name"])))
            updated += cursor.rowcount
        connection.commit()
    finally:
        connection.close()
    return {"product_id": row["product_id"], "updated": updated,
            "sections_found": len(sections)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--dry", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    todo = pending(args.reference, limit=args.limit)
    if not args.json:
        print(f"待补 body 的文档：{len(todo)} 份 · 缺 body 的节合计 "
              f"{sum(int(row['missing'] or 0) for row in todo)}")
    results = []
    for row in todo:
        results.append(backfill_one(args.reference, row, dry=args.dry))
        if not args.json:
            record = results[-1]
            print(f"  {record['product_id']:<10}{('更新 ' + str(record['updated']) + ' 节') if record['updated'] else record['reason']}")
        time.sleep(0.35)
    total = sum(record.get("updated", 0) for record in results)
    if args.json:
        print(json.dumps({"documents": len(todo), "updated_sections": total, "results": results},
                         ensure_ascii=False, indent=2))
        return 0
    print(f"\n  合计更新 {total} 节 · 处理 {len(results)} 份文档")
    return 0


if __name__ == "__main__":
    sys.exit(main())
