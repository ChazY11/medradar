#!/usr/bin/env python3
"""Why did a document yield no text: no text layer, or an extractor that cannot read it?

R79 的实测是「下载 15/15、抽取 10/15」。**把剩下 5 份一律说成「扫描件」是错的**，而这两种原因的动作完全不同：
扫描件要 OCR，抽取器覆盖不到要改解析器。判据是可测的：

    字体对象数（`/Font`）  图片对象数（`/Subtype /Image`）   结论
    >0                   ≈0                          有文本对象却读不出 -> `extractor-gap`（改解析器）
    ≈0                   >0                          纯图像页        -> `scanned`（要 OCR）
    ≈0                   ≈0                          结构性空文件    -> `blank`

实测 2026-12-11（5 份 `text_state='empty'`，全部 `reason=no_content_stream`）：

    P000006   images=15 fonts=0   -> scanned
    P010015   images=43 fonts=3   -> scanned
    P010031   images=55 fonts=3   -> scanned
    P010032   images=0  fonts=43  -> extractor-gap   ← 有 43 个字体对象，却没有一个可解析内容流
    P010033   images=0  fonts=62  -> extractor-gap

**所以 5 份里只有 3 份真的需要 OCR，2 份是我自己的解析器覆盖不到**（PDF 1.5+ 的对象流/交叉引用流）。
这个区分写进 `KNOWN_ISSUES.md`，`--write` 会把状态改成 `needs_ocr` / `needs_extractor`，
让下游不再把它们当成「收过就完事」。

用法：
    python tools/ops/pdf_extract_diagnose.py
    python tools/ops/pdf_extract_diagnose.py --write
    python tools/ops/pdf_extract_diagnose.py --json
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from medradar.radar import pdf  # noqa: E402

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
MAX_BYTES = 30 * 1024 * 1024

SCANNED = "scanned"
EXTRACTOR_GAP = "extractor-gap"
BLANK = "blank"

#: `text_state` 的可取值（`extracted | empty | failed | needs_ocr | needs_extractor`）。
STATE_OF = {SCANNED: "needs_ocr", EXTRACTOR_GAP: "needs_extractor", BLANK: "empty"}


def classify(*, text_chars: int, fonts: int, images: int, reason: str | None) -> str:
    """Turn three cheap counts into the one decision that matters: OCR, or a better parser."""
    if text_chars > 0:
        return "extracted"
    if fonts > 0 and images == 0:
        # 有字体对象却没有可解析内容流：文件里**有**文字，是解析器读不到。
        return EXTRACTOR_GAP
    if images > 0:
        return SCANNED
    if reason and "no_content_stream" in str(reason):
        return EXTRACTOR_GAP
    return BLANK


def _download(url: str, *, timeout: int = 90) -> bytes | None:
    import urllib.request

    try:
        request = urllib.request.Request(url, headers={"User-Agent": "medradar/1.0"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_BYTES + 1)
    except Exception:  # noqa: BLE001
        return None
    return data if len(data) <= MAX_BYTES else None


def diagnose(reference: str = DEFAULT_REFERENCE, *, do_write: bool = False,
             pause: float = 0.4) -> list[dict]:
    connection = sqlite3.connect(str(reference), timeout=60)
    connection.row_factory = sqlite3.Row
    try:
        rows = connection.execute(
            "SELECT document_id, product_id, source_url, text_chars, text_state"
            " FROM fda_document WHERE text_state <> 'extracted' ORDER BY product_id").fetchall()
        results = []
        for row in rows:
            data = _download(str(row["source_url"] or ""))
            if not data:
                results.append({"product_id": row["product_id"], "verdict": "unfetchable",
                                "document_id": row["document_id"]})
                continue
            extracted = pdf.extract_text(data)
            fonts = len(re.findall(rb"/Font", data))
            images = len(re.findall(rb"/Subtype\s*/Image", data))
            verdict = classify(text_chars=extracted.char_count, fonts=fonts, images=images,
                               reason=getattr(extracted, "reason", None))
            record = {"product_id": row["product_id"], "document_id": row["document_id"],
                      "bytes": len(data), "text_chars": extracted.char_count,
                      "fonts": fonts, "images": images,
                      "reason": getattr(extracted, "reason", None), "verdict": verdict}
            if do_write and verdict in STATE_OF:
                connection.execute("UPDATE fda_document SET text_state = ? WHERE document_id = ?",
                                   (STATE_OF[verdict], row["document_id"]))
                record["wrote_state"] = STATE_OF[verdict]
            results.append(record)
            time.sleep(pause)
        if do_write:
            connection.commit()
        return results
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--write", action="store_true", help="把状态改成 needs_ocr / needs_extractor")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    results = diagnose(args.reference, do_write=args.write)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0
    if not results:
        print("没有待诊断的文档（全部已抽取）。")
        return 0
    print(f"未抽取文档诊断 · {len(results)} 份")
    tally: dict[str, int] = {}
    for record in results:
        tally[record["verdict"]] = tally.get(record["verdict"], 0) + 1
        line = (f"  {record['product_id']:<10}{record['verdict']:<15}"
                f"fonts={record.get('fonts', '—'):<4}images={record.get('images', '—'):<4}"
                f"reason={record.get('reason')}")
        print(line + (f"  -> {record['wrote_state']}" if record.get("wrote_state") else ""))
    print(f"\n  汇总：{tally}")
    print("  判据：有字体对象却无可解析内容流 = 解析器覆盖不到（改解析器）；"
          "只有图片 = 扫描件（要 OCR）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
