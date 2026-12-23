#!/usr/bin/env python3
"""Build the Chinese report PDF for a flagship dossier from its structured JSON + research package.

2026-12-23: the Kimi Agent02 dossiers (11-GE-B125M, 12-PHILIPS-MX430, 13-MINDRAY-EPM10) shipped without
docs/flagship-001/<id>/<slug>-report.pdf, so the flagship detail 「下载中文报告 PDF ↓」 button answered 404.
This renders the same dossier facts (identity, key parameters with evidence grades, components, timeline, FDA
documents, clinical evidence, postmarket, patents/papers, R&D questions, unknowns/boundaries, full source list,
and the Chinese publication markdown) into a reviewable PDF. It invents nothing: every row is copied from the
JSON and carries its source ids / grade.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "docs" / "data" / "flagship"
OUT = ROOT / "docs" / "flagship-001"
FONT = "STSong-Light"
pdfmetrics.registerFont(UnicodeCIDFont(FONT))

BODY = ParagraphStyle("body", fontName=FONT, fontSize=10, leading=15, spaceAfter=4)
SMALL = ParagraphStyle("small", fontName=FONT, fontSize=8.5, leading=12, textColor=colors.HexColor("#44546a"))
H1 = ParagraphStyle("h1", fontName=FONT, fontSize=20, leading=26, spaceAfter=8)
H2 = ParagraphStyle("h2", fontName=FONT, fontSize=13.5, leading=19, spaceBefore=10, spaceAfter=5,
                    textColor=colors.HexColor("#0b3f8c"))
H3 = ParagraphStyle("h3", fontName=FONT, fontSize=11, leading=16, spaceBefore=6, spaceAfter=3)
CELL = ParagraphStyle("cell", fontName=FONT, fontSize=8.5, leading=11)
CELLB = ParagraphStyle("cellb", fontName=FONT, fontSize=8.5, leading=11, textColor=colors.HexColor("#0b3f8c"))


def esc(v) -> str:
    return html.escape("" if v is None else str(v), quote=False)


def P(text, style=BODY):
    return Paragraph(esc(text), style)


def table(rows, widths):
    t = Table(rows, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#c9d6e8")),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef4ff")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def md_flow(md: str, story: list) -> None:
    for raw in md.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("### "):
            story.append(P(line[4:].strip(), H3))
        elif line.startswith("## "):
            story.append(P(line[3:].strip(), H2))
        elif line.startswith("# "):
            story.append(P(line[2:].strip(), H1))
        elif line.lstrip().startswith(("- ", "* ")):
            story.append(P("• " + line.lstrip()[2:].strip(), BODY))
        elif line.startswith(">"):
            story.append(P(line.lstrip("> ").strip(), SMALL))
        else:
            story.append(P(line.replace("**", "").replace("|", " / "), BODY))


def build(fid: str) -> Path | None:
    dj = DATA / f"{fid}.json"
    pj = DATA / f"{fid}.research-package-v1.json"
    if not dj.is_file():
        return None
    d = json.loads(dj.read_text(encoding="utf-8"))
    pkg = json.loads(pj.read_text(encoding="utf-8")) if pj.is_file() else {}
    slug = str(d.get("slug") or re.sub(r"^\d+-", "", fid).lower())
    ident = d.get("identity") if isinstance(d.get("identity"), dict) else {}
    title = str(d.get("title_zh") or pkg.get("title_zh") or fid)
    en = str(d.get("title_en") or pkg.get("title_en") or "")
    sources = [s for s in (d.get("sources") or []) if isinstance(s, dict)]
    story: list = []
    story.append(Paragraph(esc(title), H1))
    story.append(P(en, SMALL))
    story.append(P("MedRadar 旗舰技术档案 · 中文核验报告 · 生成 " + str(d.get("generated_at") or "")[:10], SMALL))
    story.append(Spacer(1, 6))
    story.append(P("阅读边界：本报告只复述公开来源支持的内容，关键参数逐条给出证据等级与来源编号（见第 5 节来源清单）；"
                   "未公开、未核实、冲突与证据缺口在第 7 节列出，不以占位内容冒充实证。", SMALL))
    story.append(Spacer(1, 8))
    story.append(P("一、30 秒摘要", H2))
    story.append(P(str(pkg.get("executive_summary_zh") or d.get("executive_summary_zh") or "")))
    for para in (pkg.get("technical_intro_zh") or [])[:3]:
        if isinstance(para, str) and para.strip():
            story.append(P(para))
    story.append(P("二、身份与监管", H2))
    rows = [[Paragraph("字段", CELLB), Paragraph("值", CELLB)]]
    for k in ("manufacturer", "brand", "model", "specific_model", "catalog_number", "udi_di", "pma_510k", "mri_safety", "rx"):
        if ident.get(k) not in (None, "", []):
            rows.append([Paragraph(esc(k), CELL), Paragraph(esc(ident.get(k)), CELL)])
    if len(rows) > 1:
        story.append(table(rows, [38 * mm, 128 * mm]))
    reg = d.get("regulatory")
    if reg:
        story.append(P("监管记录（原文引用）：", H3))
        story.append(P(json.dumps(reg, ensure_ascii=False)[:1400], SMALL))
    kp = [k for k in (pkg.get("key_parameters") or []) if isinstance(k, dict)]
    if kp:
        story.append(P("三、关键参数与证据等级", H2))
        rows = [[Paragraph("参数", CELLB), Paragraph("值", CELLB), Paragraph("等级", CELLB), Paragraph("来源", CELLB)]]
        for k in kp:
            sid = k.get("source_ids") or ([k.get("primary_source_id")] if k.get("primary_source_id") else [])
            rows.append([Paragraph(esc(k.get("parameter") or k.get("parameter_name_zh") or ""), CELL),
                         Paragraph(esc(k.get("value") or ""), CELL),
                         Paragraph(esc(k.get("evidence_grade") or k.get("grade") or ""), CELL),
                         Paragraph(esc(", ".join(str(x) for x in sid if x)), CELL)])
        story.append(table(rows, [30 * mm, 84 * mm, 12 * mm, 30 * mm]))
    comps = [c for c in (pkg.get("components") or []) if isinstance(c, dict)]
    if comps:
        story.append(P("四、系统组成与技术结构", H2))
        for c in comps:
            story.append(P(f"• {c.get('component') or ''}：{c.get('role') or ''}（来源 {(', '.join(c.get('source_ids') or []) or '—')}；等级 {c.get('grade') or '—'}）"))
    tl = [t for t in (pkg.get("technology_timeline") or []) if isinstance(t, dict)]
    if tl:
        story.append(P("五、技术时间线", H2))
        for t in tl:
            story.append(P(f"• {t.get('date') or '—'}：{t.get('event') or ''}（来源 {', '.join(t.get('source_ids') or []) or '—'}）"))
    docs = [x for x in (pkg.get("fda_documents") or []) if isinstance(x, dict)]
    if docs:
        story.append(P("六、FDA / 监管原始文件", H2))
        for x in docs:
            story.append(P(f"• {x.get('doc_id') or x.get('title') or ''}（{x.get('type') or ''}）：{x.get('url') or ''}"))
            for kp_ in (x.get("key_pages") or [])[:4]:
                if isinstance(kp_, dict) and kp_.get("page"):
                    story.append(P(f"   - 第 {kp_.get('page')} 页：{kp_.get('excerpt') or ''}", SMALL))
    pubs = pkg.get("publications") or {}
    if isinstance(pubs, dict) and pubs:
        story.append(P("七、论文与临床证据", H2))
        for key, items in pubs.items():
            if not isinstance(items, list):
                continue
            story.append(P(str(key), H3))
            for it in items[:6]:
                if isinstance(it, dict):
                    story.append(P(f"• {it.get('title') or it.get('pmcid') or ''} — {it.get('relation') or it.get('type') or ''} {it.get('url') or ''}"))
    pm = d.get("postmarket") or {}
    if pm:
        story.append(P("八、上市后安全（MAUDE / 召回）", H2))
        story.append(P(json.dumps(pm, ensure_ascii=False)[:1200], SMALL))
    rq = [q for q in (pkg.get("rd_questions") or []) if isinstance(q, dict)]
    if rq:
        story.append(P("九、研发问题", H2))
        for q in rq:
            story.append(P(f"• {q.get('question') or ''}：{q.get('core_finding') or q.get('answer') or ''}"))
    unk = [u for u in (pkg.get("unknowns") or d.get("open_items") or []) if isinstance(u, str)]
    bnd = [b for b in (pkg.get("boundaries") or []) if isinstance(b, str)]
    if unk or bnd:
        story.append(P("十、未公开 / 待核实与证据边界", H2))
        for u in unk:
            story.append(P("• 未公开/待核实：" + u))
        for b in bnd:
            story.append(P("• 边界：" + b))
    story.append(P("十一、来源清单", H2))
    rows = [[Paragraph("ID", CELLB), Paragraph("来源", CELLB), Paragraph("等级", CELLB), Paragraph("链接", CELLB)]]
    for s in sources:
        rows.append([Paragraph(esc(s.get("id") or ""), CELL), Paragraph(esc(s.get("title") or ""), CELL),
                     Paragraph(esc(s.get("evidence_grade") or s.get("grade") or ""), CELL),
                     Paragraph(esc(s.get("url") or ""), SMALL)])
    if len(rows) > 1:
        story.append(table(rows, [10 * mm, 66 * mm, 11 * mm, 69 * mm]))
    md_file = OUT / fid / "publication-v1-zh.md"
    if md_file.is_file():
        story.append(PageBreak())
        md_flow(md_file.read_text(encoding="utf-8"), story)
    dest = OUT / fid / f"{slug}-report.pdf"
    dest.parent.mkdir(parents=True, exist_ok=True)
    SimpleDocTemplate(str(dest), pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                      topMargin=15 * mm, bottomMargin=15 * mm,
                      title=f"{title} · 中文核验报告", author="MedRadar").build(story)
    return dest


def main() -> int:
    ids = sys.argv[1:] or ["11-GE-B125M", "12-PHILIPS-MX430", "13-MINDRAY-EPM10"]
    for fid in ids:
        p = build(fid)
        print(fid, "->", p, p.stat().st_size if p else "MISSING")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
