#!/usr/bin/env python3
"""How many spec values does the 1,200-character snippet cap throw away?

**为什么必须量这个数。** R85 把「已归档但 `spec_counts` 无数值」归因到片段截断，但那是**推断**：
`fda_document_section` 存的是 `body[:1200]`（`fda_documents.SNIPPET_LIMIT`），实测 236 节里 **208 节正好 1,200 字符**。
要推动提高上限，先得知道**上限丢掉了几条数值**。

做法：对同一份 PDF，一次用**完整段落**跑 `specs_from_sections`，一次把段落截到 1,200 再跑，两次相减就是上限的代价。
**同一份文档、同一套规则、只改输入长度**——否则比较不成立。

用法：
    python tools/ops/snippet_cap_cost.py --limit 10
    python tools/ops/snippet_cap_cost.py --limit 10 --json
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

from medradar.radar import fda_documents, pdf  # noqa: E402
from medradar.radar.specs import specs_from_sections  # noqa: E402

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
CAP = fda_documents.SNIPPET_LIMIT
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


def compare(product_id: str, sections_full: dict[str, str]) -> dict:
    """Count spec values on the full bodies and on the 1,200-character truncation.

    **同一份文档、同一套规则、只改输入长度**：否则「上限丢掉了什么」比较不成立。
    """
    capped = {name: body[:CAP] for name, body in sections_full.items()}
    values_full = len(specs_from_sections(product_id, sections_full).parameters)
    values_capped = len(specs_from_sections(product_id, capped).parameters)
    return {"sections": len(sections_full), "values_full": values_full,
            "values_capped": values_capped, "lost": max(0, values_full - values_capped),
            "capped_chars": sum(len(body) for body in capped.values()),
            "full_chars": sum(len(body) for body in sections_full.values())}


def measure_one(product_id: str, url: str) -> dict:
    data = _download(url)
    if not data:
        return {"product_id": product_id, "error": "download-failed"}
    extracted = pdf.extract_text(data)
    text = getattr(extracted, "text", "") or ""
    sections = fda_documents.find_sections(text)
    full = {str(section.get("section_name") or ""): str(section.get("body") or "")
            for section in sections}
    record = {"product_id": product_id, "url": url, "text_chars": len(text)}
    record.update(compare(product_id, full))
    return record


def candidates(reference: str, *, limit: int) -> list[tuple[str, str]]:
    """Archived PMAs whose `spec_counts` row has zero values - the population the cap may be hiding."""
    connection = sqlite3.connect(f"file:{reference}?mode=ro", uri=True, timeout=30)
    try:
        rows = connection.execute(
            "SELECT DISTINCT d.product_id, d.source_url FROM fda_document d"
            " WHERE d.text_state='extracted' AND d.product_id IS NOT NULL").fetchall()
    finally:
        connection.close()
    radar = sqlite3.connect("file:/srv/medradar/data/radar/radar.db?mode=ro", uri=True, timeout=30)
    try:
        zero = {row[0] for row in radar.execute(
            "SELECT identifier FROM spec_counts WHERE specs = 0")}
    finally:
        radar.close()
    picked = [(str(product), str(url)) for product, url in rows if str(product) in zero]
    return picked[:limit]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    todo = candidates(args.reference, limit=args.limit)
    results = []
    for product_id, url in todo:
        results.append(measure_one(product_id, url))
        time.sleep(0.4)
    if args.json:
        print(json.dumps({"cap": CAP, "sampled": len(results), "results": results}, ensure_ascii=False, indent=2))
        return 0
    print(f"片段上限 {CAP} 字的代价 · 抽样 {len(results)} 份（已归档但 spec_counts = 0）")
    for record in results:
        if "error" in record:
            print(f"  {record['product_id']:<10} {record['error']}")
            continue
        print(f"  {record['product_id']:<10} 正文 {record['text_chars']:>7,} · {record['sections']} 节 · "
              f"全文数值 {record['values_full']:>2} · 截断后 {record['values_capped']:>2} · 丢掉 {record['lost']}")
    lost = sum(record.get("lost", 0) for record in results)
    full_total = sum(record.get("values_full", 0) for record in results)
    print(f"\n  合计：全文 {full_total} 条 · 截断后 {full_total - lost} 条 · 丢掉 {lost} 条")
    return 0


if __name__ == "__main__":
    sys.exit(main())
