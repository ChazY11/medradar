#!/usr/bin/env python3
"""Read-only audit of all compiled Research Center PDFs.

Requires pymupdf and Pillow in the audit environment. No source PDF is written.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
import sys
from datetime import datetime, timezone

import pymupdf
from PIL import Image, ImageDraw

REPO = Path(__file__).resolve().parents[2]
DATA = REPO / "medradar/radar/library_data"
OUT = REPO / "docs/showcase-001/screenshots"
RUNS = REPO / "verifier/runs"


def compact(value: str) -> str:
    return re.sub(r"\s+", "", value or "")


def contact_sheet(entries: list[tuple[str, Path]], destination: Path) -> None:
    columns, rows = 4, 3
    cell_w, cell_h = 320, 470
    sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), "#e5e9eb")
    draw = ImageDraw.Draw(sheet)
    for index, (label, path) in enumerate(entries):
        document = pymupdf.open(path)
        page = document[-1] if "-last-" in destination.name else document[0]
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(0.48, 0.48), alpha=False)
        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
        x = (index % columns) * cell_w
        y = (index // columns) * cell_h
        draw.text((x + 12, y + 10), label, fill="#082d4f")
        sheet.paste(image, (x + 12, y + 34))
        document.close()
    sheet.save(destination, optimize=True)


def main() -> int:
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    reports = manifest["reports"]
    OUT.mkdir(parents=True, exist_ok=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    audits: list[dict] = []
    all_errors: list[str] = []
    all_warnings: list[str] = []
    first_entries: list[tuple[str, Path]] = []
    last_entries: list[tuple[str, Path]] = []

    for report in reports:
        rid = report["id"]
        path = DATA / report["pdf"]
        html_path = DATA / report["html"]
        result: dict = {"id": rid, "file": report["pdf"], "bytes": path.stat().st_size}
        errors: list[str] = []
        warnings: list[str] = []
        try:
            document = pymupdf.open(path)
            pages = len(document)
            texts = [page.get_text() for page in document]
            full_text = "\n".join(texts)
            blank_pages: list[int] = []
            footer_errors: list[int] = []
            raster_images = 0
            low_dpi: list[dict] = []
            vector_pages = 0
            drawings = 0
            for index, page in enumerate(document):
                number = index + 1
                page_images = page.get_images(full=True)
                page_drawings = page.get_drawings()
                drawings += len(page_drawings)
                if page_drawings:
                    vector_pages += 1
                raster_images += len(page_images)
                if len(texts[index].strip()) < 20 and not page_images and not page_drawings:
                    blank_pages.append(number)
                expected_footer = f"MedRadar Research · {rid} · 第 {number} / {pages} 页"
                if expected_footer not in texts[index]:
                    footer_errors.append(number)
                for image in page_images:
                    xref, width, height = image[0], image[2], image[3]
                    for rect in page.get_image_rects(xref):
                        if rect.width > 0 and rect.height > 0:
                            dpi = min(width / (rect.width / 72), height / (rect.height / 72))
                            if dpi < 120:
                                low_dpi.append({"page": number, "xref": xref, "dpi": round(dpi, 1)})
            fonts = sorted({font[3] for page_number in range(pages) for font in document.get_page_fonts(page_number, full=True) if font[3]})
            last_footer = f"MedRadar Research · {rid} · 第 {pages} / {pages} 页"
            last_page_content_chars = len(compact(texts[-1].replace(last_footer, "")))
            embedded_cjk = False
            for page_number in range(min(2, pages)):
                for font in document.get_page_fonts(page_number, full=True):
                    if "YaHei" in font[3] or "CJK" in font[3] or "Song" in font[3]:
                        try:
                            if len(document.extract_font(font[0])[3]) > 1000:
                                embedded_cjk = True
                        except Exception:
                            pass
            result.update({
                "pages": pages,
                "html_exists": html_path.is_file(),
                "html_images": len(re.findall(r"<img\b", html_path.read_text(encoding="utf-8"))),
                "title_corresponds": compact(report["title"]) in compact(texts[0]),
                "first_page_header": "MEDRADAR RESEARCH" in texts[0] and rid in texts[0],
                "running_header_after_first": all("MEDRADAR RESEARCH" in text for text in texts[1:]),
                "footer_page_numbers_all_match": not footer_errors,
                "footer_errors": footer_errors,
                "blank_pages": blank_pages,
                "last_page_content_chars": last_page_content_chars,
                "near_empty_final_page": last_page_content_chars < 260,
                "chinese_text_extractable": bool(re.search(r"[\u4e00-\u9fff]{8}", full_text)),
                "embedded_cjk_font": embedded_cjk,
                "fonts": fonts,
                "sources_present": "来源" in full_text and "机构" in full_text,
                "limitations_present": "研究局限" in full_text,
                "raster_images": raster_images,
                "vector_pages": vector_pages,
                "vector_drawing_operations": drawings,
                "low_dpi_images": low_dpi,
                "page_size_points": [round(document[0].rect.width, 2), round(document[0].rect.height, 2)],
            })
            if not result["title_corresponds"]:
                errors.append("首页标题与 manifest 不对应")
            if not result["html_exists"]:
                errors.append("HTML 文件缺失")
            if not result["first_page_header"]:
                errors.append("首页出版标识或报告号缺失")
            if footer_errors:
                errors.append(f"页脚页码异常: {footer_errors}")
            if blank_pages:
                errors.append(f"疑似空白页: {blank_pages}")
            if not result["chinese_text_extractable"] or not embedded_cjk:
                errors.append("中文提取或嵌入中文字体异常")
            if not result["sources_present"] or not result["limitations_present"]:
                errors.append("来源或研究局限缺失")
            if result["html_images"] and not raster_images and not drawings:
                errors.append("HTML 有图但 PDF 未检测到栅格图或矢量绘制")
            if low_dpi:
                warnings.append(f"{len(low_dpi)} 个栅格图有效 DPI 低于 120")
            if last_page_content_chars < 260:
                warnings.append(f"末页仅 {last_page_content_chars} 个非空白字符，存在孤行或近空白尾页")
            if not result["running_header_after_first"]:
                warnings.append("后续页无重复报告标题页眉；仅有报告号与页码页脚")
            document.close()
        except Exception as error:
            errors.append(f"PDF 解析失败: {type(error).__name__}: {error}")
        result["errors"] = errors
        result["warnings"] = warnings
        audits.append(result)
        all_errors.extend(f"{rid}: {error}" for error in errors)
        all_warnings.extend(f"{rid}: {warning}" for warning in warnings)
        first_entries.append((rid, path))
        last_entries.append((rid, path))
        if rid in {"A01", "B01", "D01", "E01"}:
            document = pymupdf.open(path)
            pixmap = document[0].get_pixmap(matrix=pymupdf.Matrix(1.35, 1.35), alpha=False)
            pixmap.save(OUT / f"pdf-{rid}-first.png")
            document.close()

    sheets: list[str] = []
    for kind, entries in (("first", first_entries), ("last", last_entries)):
        for batch in range(3):
            destination = OUT / f"pdf-{kind}-pages-{batch + 1}.png"
            contact_sheet(entries[batch * 12:(batch + 1) * 12], destination)
            sheets.append(str(destination.relative_to(REPO)))

    output = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "command": "python3 docs/showcase-001/pdf_audit.py",
        "reports": len(reports),
        "pages": sum(item.get("pages", 0) for item in audits),
        "errors": all_errors,
        "warnings": all_warnings,
        "contact_sheets": sheets,
        "scope": "全部PDF全页文本/字体/页脚/空白页/栅格DPI/矢量绘制检查；全部首页与末页联系表；A01/B01/D01/E01高分辨率首页。未逐页人工校对全部语义与分页美学。",
        "audits": audits,
    }
    (RUNS / "research-center-pdf-audit.json").write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    exit_code = 1 if all_errors else 0
    values = f"reports={len(reports)} pages={output['pages']} errors={len(all_errors)} warnings={len(all_warnings)} sheets={len(sheets)}"
    with (RUNS / "research-center-v15.log").open("a", encoding="utf-8") as handle:
        handle.write(f"\ntimestamp={output['timestamp']}\ncommand={output['command']}\nexit_code={exit_code}\nvalues={values}\n")
        for error in all_errors:
            handle.write(f"FAIL | PDF | {error}\n")
    print(json.dumps({"exit_code": exit_code, "values": values, "errors": all_errors, "warnings_sample": all_warnings[:12], "sheets": sheets}, ensure_ascii=False, indent=2))
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
