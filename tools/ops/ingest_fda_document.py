"""把一份真实 FDA 文件抓下来、抽正文、切段落、写进 `fda_document*` 两张表。

用法
----
    # 用 ENG-220 实测过的两份种子文件
    python tools/ops/ingest_fda_document.py --db /srv/medradar/reference_slim.db \
        --url https://www.accessdata.fda.gov/cdrh_docs/pdf26/K263827.pdf

    # 只看抽到哪些段落，不写库
    python tools/ops/ingest_fda_document.py --url URL --dry

    # 写完之后四层查回
    python tools/ops/ingest_fda_document.py --db DB --trace K263827

依赖：`pdftotext`（poppler-utils）。缺它时明确报错，不静默降级——没抽到文本的文件
会被记成 `text_state='empty'`，但**那是因为文件真的没抽出字符，不是因为工具没装**。
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar import fda_documents as store  # noqa: E402

UA = "Mozilla/5.0 (compatible; MedRadar-device-intel/0.2)"


def fetch(url: str, *, timeout: float = 90.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def pdf_text(data: bytes) -> tuple[str, int | None]:
    """返回 (正文, 页数)。页数取不到就 None——不编造。"""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "doc.pdf"
        path.write_bytes(data)
        try:
            result = subprocess.run(["pdftotext", "-layout", str(path), "-"],
                                    capture_output=True, timeout=180, check=False)
        except FileNotFoundError:
            raise SystemExit("缺 pdftotext（apt install poppler-utils）——不静默降级")
        text = result.stdout.decode("utf-8", errors="replace")
        pages: int | None = None
        try:
            info = subprocess.run(["pdfinfo", str(path)], capture_output=True, timeout=60, check=False)
            for line in info.stdout.decode("utf-8", errors="replace").splitlines():
                if line.lower().startswith("pages:"):
                    pages = int(line.split(":", 1)[1].strip())
                    break
        except (FileNotFoundError, ValueError):
            pages = None
    return text, pages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="ingest_fda_document")
    parser.add_argument("--url", default="", help="FDA 文件 URL（cdrh_docs）")
    parser.add_argument("--db", default="", help="目标库（reference_slim.db）")
    parser.add_argument("--kind", default="", help="覆盖提交类型标注")
    parser.add_argument("--product", default="", help="覆盖产品标识（默认从 URL 取 K/P 号）")
    parser.add_argument("--dry", action="store_true", help="只抽不写")
    parser.add_argument("--trace", default="", help="四层查回某个产品标识")
    parser.add_argument("--coverage", action="store_true", help="给验收用的计数")
    args = parser.parse_args(argv)

    if args.trace or args.coverage:
        if not args.db:
            raise SystemExit("--trace/--coverage 需要 --db")
        connection = store.connect(args.db)
        try:
            if args.trace:
                rows = store.trace(connection, args.trace)
                print(f"  {args.trace}: {len(rows)} 行（[A] = 官方文件原文，Level A 直接证据）")
                for row in rows:
                    head = f"{row['submission_kind']:12s} {row['section_name'] or '（无段落）':28s}"
                    span = f"[{row['char_start']}-{row['char_end']}]" if row['section_name'] else ""
                    print(f"    [{row['evidence_level']}] {head} {span}")
                    if row["snippet"]:
                        print(f"      {row['snippet'][:110].replace(chr(10), ' ')}")
            else:
                print("  ", store.coverage(connection))
        finally:
            connection.close()
        return 0

    if not args.url:
        raise SystemExit("给 --url，或用 --trace/--coverage")

    data = fetch(args.url)
    text, pages = pdf_text(data)
    sections = store.find_sections(text)
    product = args.product or store.product_id_from_url(args.url)
    kind = args.kind or store.guess_submission_kind(args.url)

    print(f"  {product} · {kind} · {len(data):,} B · sha256={store.digest(data)[:16]}…")
    print(f"  正文 {len(text):,} 字符 · 页数 {pages} · 段落 {len(sections)}")
    for section in sections:
        print(f"    {section['section_name']:28s} [{section['char_start']}-{section['char_end']}] "
              f"{len(section['body'])} 字符 · {section['heading_text']}")

    if args.dry:
        return 0
    if not args.db:
        raise SystemExit("写库需要 --db")

    connection = store.connect(args.db)
    try:
        document = store.Document(
            product_id=product, submission_kind=kind, source_url=args.url,
            sha256=store.digest(data), bytes=len(data), pages=pages,
            text_chars=len(text), text_state="extracted" if text.strip() else "empty",
            title=product, fetched_at=store._now(),
            licence_note="FDA 公开文件（accessdata.fda.gov），仅作事实引用",
        )
        document_id = store.store_document(connection, document)
        total = store.store_sections(connection, document_id, sections)
        print(f"  入库 document_id={document_id} · 该文件段落 {total} 条")
    finally:
        connection.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
