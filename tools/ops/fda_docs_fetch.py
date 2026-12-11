#!/usr/bin/env python3
"""Fetch the SSED documents the gap list proves are public.

R78 把「34 台器械只有 15 份 FDA 文档」从一句存量事实变成了一张可执行清单：158 个 PMA 主体里 146 个未收，
抽查 10 个**全部公开可得**。这一轮把它真的下载进库。

**复用包里已有的东西，不重写：**

* `medradar.radar.pdf.extract_text` —— 纯 Python 抽文本（不依赖 `pdftotext` 二进制）；
* `medradar.radar.fda_documents` —— `store_document` / `find_sections` / `store_sections` / `digest`；
* `tools.ops.fda_docs_gap` —— 主体清单、已收集合、可推导 URL、可得性探测。

**这一轮同时修一个数据卫生问题**：库里那 15 份的 `source_url` 都只记到目录（`…/cdrh_docs`），
无法据以复取。现在记**真正命中的那条 URL**，因为 R78 已经证明「目录形态不是从年份推出来的」。

用法：
    python tools/ops/fda_docs_fetch.py --limit 5 --dry
    python tools/ops/fda_docs_fetch.py --limit 5
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from medradar.radar import fda_documents, pdf  # noqa: E402
from tools.ops.fda_docs_gap import archived, candidates, probe, subjects  # noqa: E402
from tools.ops.not_a_summary import classify_unreadable  # noqa: E402
from tools.ops.pdf_extract_diagnose import STATE_OF, classify  # noqa: E402

DEFAULT_RADAR = "/srv/medradar/data/radar/radar.db"
DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
MAX_BYTES = 25 * 1024 * 1024


def _download(url: str, *, timeout: int = 90) -> bytes | None:
    import urllib.request

    try:
        request = urllib.request.Request(url, headers={"User-Agent": "medradar/1.0"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            data = response.read(MAX_BYTES + 1)
    except Exception:  # noqa: BLE001 - an unfetchable document is a result, not a crash
        return None
    return data if len(data) <= MAX_BYTES else None


#: 非摘要文档的特征。**实测 2026-12-12**：P220013 与 K253508 在 P{n}B.pdf / K{n}.pdf 下是**信**
#: （Dear … 抬头、PAS 目标、转递函），正文 1.4–1.6 万字却一个段落也识别不出——不是标题识别坏了，是文档类型错了。
#: 判据只看正文开头，命中就换同编号的其它后缀再试一次。
_NON_SUMMARY = ("dear ", "sincerely", "approval order", "post-approval study", "pas protocol",
                "transmittal", "re: ", "dear sir", "dear madam")

#: 一段「像摘要」的正文该出现这些段落标题之一，否则不值得入库。
_SUMMARY_MARKERS = ("device description", "indications for use", "intended use", "substantive",
                    "substantial equivalence", "technological characteristics", "performance testing",
                    "principles of operation", "sterilization", "summary of safety")


def looks_like_non_summary(text: str) -> str | None:
    """Return the matched evidence when the document is a letter rather than a summary.

    **只在「像信」且「完全不像摘要」时才判非摘要**：两个条件都要满足，否则一封提到 device description 的转递函
    会被当成摘要存下来，而一份没有这些词的短摘要会被误杀。
    """
    head = (text or "")[:4000].lower()
    if not head.strip():
        return None
    letter = next((marker for marker in _NON_SUMMARY if marker in head), None)
    if letter is None:
        return None
    if any(marker in head for marker in _SUMMARY_MARKERS):
        return None
    return letter


def fetch_one(pma: str, *, dry: bool = False, allow_alternate: bool = True) -> dict:
    """Find an answering URL, download, extract, and (unless dry) store."""
    for url in candidates(pma):
        if probe(url) != "available":
            continue
        record: dict = {"pma": pma, "url": url}
        if dry:
            record["stored"] = False
            return record
        data = _download(url)
        if not data:
            record.update(stored=False, reason="download-failed")
            return record
        extracted = pdf.extract_text(data)
        text = getattr(extracted, "text", "") or ""
        # PdfText 没有 pages 字段（它是纯 Python 抽取，不解析页数）。旧行有页数是另一条路径写的；
        # 这里如实记 None，并把抽取器的自我诊断一起带上——抽不出文本要能说明为什么。
        import re as _re

        # R80 的判据搬进采集路径：抽不出文本时按对象计数分类，而不是一律记 empty。
        # 有字体对象却无可解析内容流是**解析器的盲区**（needs_extractor），只有图片才是扫描件（needs_ocr）。
        fonts = len(_re.findall(rb"/Font", data))
        images = len(_re.findall(rb"/Subtype\s*/Image", data))
        verdict = classify(text_chars=len(text), fonts=fonts, images=images,
                           reason=getattr(extracted, "reason", None))
        text_state = STATE_OF.get(verdict, "extracted" if text.strip() else "empty")
        sections = fda_documents.find_sections(text) if text.strip() else []
        # 抽到了正文但一个段落都没有，且像信：换同编号的其它后缀再试，**别把信存成「已覆盖」**。
        letter = looks_like_non_summary(text)
        if not sections and not letter:
            # 抽到了正文却一个段落也没有：**分辨它是什么**，别让它以 extracted 的身份混进「我们有的文档」。
            unreadable = classify_unreadable(text)
            if unreadable:
                record.update(unreadable_state=unreadable)
                text_state = unreadable
        if letter and not sections and allow_alternate:
            for other in candidates(pma):
                if other == url or probe(other) != "available":
                    continue
                other_data = _download(other)
                if not other_data:
                    continue
                other_text = getattr(pdf.extract_text(other_data), "text", "") or ""
                other_sections = fda_documents.find_sections(other_text) if other_text.strip() else []
                if other_sections and not looks_like_non_summary(other_text):
                    record.update(replaced_url=url, replaced_reason=f"non-summary:{letter}")
                    url, data, text, extracted = other, other_data, other_text, pdf.extract_text(other_data)
                    sections = other_sections
                    fonts = len(_re.findall(rb"/Font", data))
                    images = len(_re.findall(rb"/Subtype\s*/Image", data))
                    verdict = classify(text_chars=len(text), fonts=fonts, images=images,
                                       reason=getattr(extracted, "reason", None))
                    text_state = STATE_OF.get(verdict, "extracted" if text.strip() else "empty")
                    break
            else:
                # 换不到有段落的文档：**如实记成「公开的只有信」**，而不是让它冒充「已覆盖的文档」。
                record.update(non_summary=letter)
                text_state = "no_summary"
        record.update(bytes=len(data), pages=None, text_chars=len(text),
                      has_text_layer=getattr(extracted, "has_text_layer", None),
                      extract_reason=getattr(extracted, "reason", None),
                      verdict=verdict, text_state=text_state, fonts=fonts, images=images)
        connection = fda_documents.connect(DEFAULT_REFERENCE)
        try:
            document = fda_documents.Document(
                product_id=pma,
                submission_kind=("510k_summary" if pma.startswith("K")
                                 else fda_documents.guess_submission_kind(url)),
                # **记真正命中的 URL。** 库里旧行的 `source_url` 只到目录，复取不了。
                source_url=url,
                sha256=fda_documents.digest(data),
                bytes=len(data),
                pages=None,
                text_chars=len(text),
                # 抽不出文本必须记为 `empty`，不能静默当成功。
                text_state=text_state,
                title=pma,
                fetched_at=fda_documents._now(),
                licence_note="FDA 公开文件（accessdata.fda.gov），仅作事实引用",
            )
            document_id = fda_documents.store_document(connection, document)
            sections = fda_documents.find_sections(text) if text.strip() else []
            if sections:
                fda_documents.store_sections(connection, document_id, sections)
            connection.commit()
            record.update(stored=True, document_id=document_id, sections=len(sections),
                          section_names=[str(s.get("section_name") or s.get("name"))[:28] for s in sections][:6])
        finally:
            connection.close()
        return record
    record = {"pma": pma, "stored": False, "reason": "no-url-answered", "tried": candidates(pma)[:3]}
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--radar", default=DEFAULT_RADAR)
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--dry", action="store_true", help="只找 URL，不下载不写库")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    held = archived(DEFAULT_REFERENCE)
    todo = [pma for pma in subjects(args.radar) if pma not in held][:args.limit]
    results = []
    for pma in todo:
        record = fetch_one(pma, dry=args.dry)
        results.append(record)
        if not args.json:
            if record.get("stored"):
                print(f"  {pma}  +{record['bytes']:,}B  {record['text_chars']:,} 字符 · "
                      f"{record.get('sections', 0)} 节 · {record.get('text_state')} · {record['url']}")
            else:
                why = record.get("reason") or record.get("extract_reason") or "unknown"
                chars = record.get("text_chars")
                extra = f" · 抽取 {chars} 字符（{why}）" if chars == 0 else ""
                print(f"  {pma}  未收（{why}）{extra}")
        time.sleep(0.6)
    if args.json:
        print(json.dumps({"held": len(held), "requested": len(todo), "results": results},
                         ensure_ascii=False, indent=2))
        return 0
    stored = [r for r in results if r.get("stored")]
    print(f"\n  已收 {len(stored)}/{len(todo)} 份 · 库内原有 {len(held)} 份 · 现在 {len(held) + len(stored)} 份")
    return 0


if __name__ == "__main__":
    sys.exit(main())
