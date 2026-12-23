# -*- coding: utf-8 -*-
"""FLAGSHIP-001 product surfaces: /flagship and /flagship/farawave-31mm.
Server-rendered from docs/data/flagship/*.json; no fabricated data.
"""
from __future__ import annotations
import html
import json
import re
from pathlib import Path
from urllib.parse import quote
from typing import Any

SLUGS = {
    "FARAWAVE-01": "farawave-31mm",
    "02-MICRA-AV2": "micra-av2",
    "03-TRICLIP-G4": "triclip-g4",
    "04-EVOQUE": "evoque",
    "05-VOLUSON-SIGNATURE-20": "voluson-signature-20",
    "06-INTELLIVUE-MX850": "intellivue-mx850",
    "07-EVITA-V800": "evita-v800",
    "08-HUGO-RAS": "hugo-ras",
    "09-HARMONIC-1100": "harmonic-1100",
    "10-MASIMO-ROOT": "masimo-root",
    # Kimi Agent02 (PR #2238): three new flagship dossiers merged 2026-12-23.
    "11-GE-B125M": "ge-b125m",
    "12-PHILIPS-MX430": "philips-mx430",
    "13-MINDRAY-EPM10": "mindray-epm10",
}
_NAME_TO_SLUG = {v: k for k, v in SLUGS.items()}
_CACHE: dict[str, object] = {}

def _fleet_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "docs/data/flagship-fleet"


_FLEET_DIR = Path(__file__).resolve().parents[2] / "docs/data/flagship-fleet"
_FLEET_IDS: set[str] = set()
_FLEET_ROWS: list[dict[str, Any]] = []

def _data_dir() -> Path:
    here = Path(__file__).resolve()
    for p in (here.parents[2] / "docs/data/flagship", here.parents[1] / "library_data/flagship"):
        if p.is_dir():
            return p
    return here.parents[2] / "docs/data/flagship"

def _load(name: str):
    key = name
    if key in _CACHE:
        return _CACHE[key]
    value = None
    for base in (_data_dir(), _FLEET_DIR):
        try:
            p = base / f"{name}.json"
            if p.is_file():
                value = json.loads(p.read_text(encoding="utf-8"))
                break
        except Exception:
            value = None
    _CACHE[key] = value
    return value


def _factory_verified_index():
    try:
        from .factory_verified_data import INDEX as _INDEX
    except Exception:
        return []
    out = []
    for row in (_INDEX.get("rows") if isinstance(_INDEX, dict) else []) or []:
        if isinstance(row, dict) and isinstance(row.get("slug"), str):
            slug = row["slug"]
            if slug and all(c.isalnum() or c in "-_" for c in slug):
                out.append(row)
    return out


def _factory_verified(slug):
    if not isinstance(slug, str) or not slug or any(not (c.isalnum() or c in "-_") for c in slug):
        return None
    if slug not in {r["slug"] for r in _factory_verified_index()}:
        return None
    try:
        from .factory_verified_data import PROFILES
        data = PROFILES.get(slug)
    except Exception:
        return None
    return data if isinstance(data, dict) and data.get("status") == "verified_batch" else None


def _factory_verified_index_html():
    rows = _factory_verified_index()
    if not rows:
        return ""
    cards = []
    for row in rows:
        slug = str(row.get("slug") or "")
        lims = row.get("limitations") or []
        lim_txt = ("；限制：" + " / ".join(str(x) for x in lims[:2])) if lims else ""
        pdf = str(row.get("pdf") or ("/flagship/" + slug + "/report.pdf"))
        cards.append(
            '<article class="fp-card fv-card"><div class="fp-card-visual fv-visual">' + _verified_visual(slug, row.get("title_zh") or slug) + '</div><div class="fv-badge">批次核验档案 · 代理核验</div>'
            '<h3><a href="/flagship/' + _e(slug) + '">' + _e(row.get("title_zh") or slug) + '</a></h3>'
            '<p class="fp-small">' + _e(row.get("manufacturer") or "—") + ' · K 号 ' + _e(row.get("k_number") or "—")
            + ' · 产品代码 ' + _e(row.get("product_code") or "—") + '</p>'
            '<p class="fp-small">UDI-DI ' + _e(row.get("udi_di") or "—") + ' · 证据 ' + str(row.get("evidence_count") or 0)
            + ' 条 · 核验于 ' + _e(str(row.get("reviewed_at") or "")[:10]) + _e(lim_txt) + '</p>'
            '<p class="fp-small"><a href="/flagship/' + _e(slug) + '">查看核验档案 →</a> · '
            '<a href="' + _e(pdf) + '">下载核验版 PDF ↓</a></p></article>')
    return (
        '<section id="factory-verified" class="fv-wrap" aria-labelledby="fv-title">'
        '<div class="fv-head"><div><div class="fp-eyebrow">FLAGSHIP FACTORY-001 · 批次核验档案</div>'
        '<h2 id="fv-title">批次核验档案（代理核验 · ' + str(len(rows)) + ' 款）</h2>'
        '<p class="fp-sub">来自 Newhost 200 款自动化流水线中通过官方契约 QA 零失败与代理核验的子集。它们是批次核验档案，不等于既有十旗舰完整档案；每页明确列出来源、参数、限制与核验版 PDF，未核实字段不补写。</p></div>'
        '<a class="fp-chip fp-chip--accent" href="/flagship">回到十旗舰</a></div>'
        '<div class="fp-index-grid fv-grid">' + "".join(cards) + '</div></section>')




def _factory_verified_peers_html(slug, d):
    pf = d.get("product_family") or {}
    fam = str(pf.get("family_id") or "")
    if not fam:
        return ""
    try:
        from .factory_verified_data import PROFILES
    except Exception:
        return ""
    peers = []
    for other, prof in PROFILES.items():
        if other == slug or not isinstance(prof, dict):
            continue
        other_fam = str((prof.get("product_family") or {}).get("family_id") or "")
        if other_fam == fam:
            peers.append('<li><a href="/flagship/' + _e(other) + '">' + _e(str(prof.get("title_zh") or other)) + '</a></li>')
    if not peers:
        return ""
    return ('<section class="fv-peers" aria-labelledby="fv-peers-title"><h2 id="fv-peers-title">同产品族批次档案</h2>'
            '<ul>' + "".join(peers) + '</ul></section>')

def factory_verified_html(slug):
    d = _factory_verified(slug)
    if not d:
        return None
    from .pages import layout
    idn = d.get("identity") or {}
    title = _e(d.get("title_zh") or slug)
    ten = _e(d.get("title_en") or "")
    specs = d.get("key_parameters") or []
    if specs:
        rows = "".join(
            '<tr><td>' + _e(str(p.get("parameter") or "参数")) + '</td><td>' + _e(str(p.get("value") or ""))
            + ((' ' + _e(str(p.get("unit"))) ) if p.get("unit") else "")
            + '</td><td>' + _e(str(p.get("source_excerpt") or "—")) + '</td></tr>' for p in specs if isinstance(p, dict))
        spec_html = '<div class="fv-table-wrap" role="region" aria-label="已核实关键参数表" tabindex="0"><table class="fv-table" aria-labelledby="fv-params"><thead><tr><th scope="col">参数</th><th scope="col">已核实值</th><th scope="col">来源摘录（C 级 / 未人工重核）</th></tr></thead><tbody>' + rows + '</tbody></table></div>'
    else:
        spec_html = '<p class="fp-small">未提取到可核验的数值参数；具体缺口见下方限制。</p>'
    srcs = []
    for s in d.get("sources") or []:
        if not isinstance(s, dict):
            continue
        url = str(s.get("url") or "")
        label = _e(str(s.get("title") or s.get("kind") or "公开来源"))
        if url:
            srcs.append('<li><a href="' + _e(url) + '" target="_blank" rel="noopener noreferrer">' + label + '</a> · 等级 '
                        + _e(str(s.get("grade") or "C")) + ' · ' + str(s.get("bytes") or 0) + ' 字节</li>')
        else:
            srcs.append('<li>' + label + '</li>')
    src_html = '<ul>' + ("".join(srcs) or "<li>未记录来源</li>") + '</ul>'
    lims = d.get("limitations") or []
    lim_html = '<ul>' + ("".join('<li>' + _e(str(x)) + '</li>' for x in lims) if lims else '<li>无额外限制记录（仍为非完整旗舰的批次核验档案）</li>') + '</ul>'
    rev = d.get("review") or {}
    pdf = d.get("pdf") or {}
    cand = d.get("candidates") or {}
    style = ('<style>' + PAGE_CSS +
             '.fv-wrap{margin:30px 0 10px;padding:20px;border:1px solid var(--fp-line);border-radius:14px;background:#f8fbff}'
             '.fv-head{display:flex;flex-wrap:wrap;gap:10px;justify-content:space-between;align-items:flex-start}'
             '.fv-badge{display:inline-block;font-size:11px;font-weight:700;color:#0b5aa5;background:#e3efff;border:1px solid #b7d1f5;border-radius:999px;padding:2px 8px}'
             '.fv-card{border:1px solid var(--fp-line)}'
             '.fv-table{width:100%;border-collapse:collapse;margin:8px 0}'
             '.fv-table th,.fv-table td{border:1px solid var(--fp-line);padding:6px 8px;text-align:left;vertical-align:top;font-size:13px;overflow-wrap:anywhere}'
             '.fv-meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:8px;margin:12px 0}'
             '.fv-meta div{border:1px solid var(--fp-line);border-radius:8px;padding:8px 10px;background:#fff}'
             '.fv-meta b{display:block;font-size:11px;color:var(--fp-muted)}'
             '.fp-back-row a{display:inline-flex;align-items:center;min-height:44px;margin-right:12px}'
             '.fv-table-wrap{overflow-x:auto;max-width:100%}'
             '.fv-peers ul{list-style:none;padding:0;margin:6px 0;display:flex;flex-wrap:wrap;gap:8px 16px}'
             '.fv-peers a{display:inline-flex;align-items:center;min-height:44px}'
             '</style>')
    body = (style + '<div class="fp fv-detail"><nav class="fp-crumb" aria-label="面包屑"><a href="/flagship">旗舰技术档案</a> <span aria-hidden="true">/</span> '
            '<a href="/flagship#factory-verified">批次核验档案</a> <span aria-hidden="true">/</span> <span>' + title + '</span></nav>'
            '<div class="fv-badge">FLAGSHIP FACTORY-001 · 批次核验档案（代理核验）</div>'
            + _verified_visual(slug, d.get("title_zh") or slug, detail=True)
            + '<h1>' + title + '</h1><p class="fp-sub" lang="en">' + ten + '</p>'
            '<div class="fp-focusbox"><b>阅读边界：</b>本页为 200 款自动化流水线中通过官方契约 QA 零失败与代理核验的批次档案，并非既有十旗舰完整档案；草稿/核验信息与限制逐项列出，不补写未公开或未核实内容。</div>'
            '<div class="fv-meta">' + ('<div><b>产品族 / 领域</b>' + _e(str((d.get("product_family") or {}).get("name_zh") or "—")) + ((' · ' + _e(str((d.get("product_family") or {}).get("category") or ""))) if (d.get("product_family") or {}).get("category") else '') + '</div><div><b>目录名（中文）</b>' + _e(str((d.get("product_family") or {}).get("catalog_name_zh") or "—")) + '</div>') + '<div><b>K 号</b>' + _e(str(idn.get("k_number") or "—")) + '</div><div><b>申请人 / 制造商</b>'
            + _e(str(idn.get("manufacturer") or "—")) + '</div><div><b>产品代码</b>' + _e(str(idn.get("product_code") or "—"))
            + '</div><div><b>UDI-DI</b>' + _e(str(idn.get("udi_di") or "—")) + '</div><div><b>核验时间</b><time datetime="'
            + _e(str(rev.get("reviewed_at") or "")) + '">' + _e(str(rev.get("reviewed_at") or "—")) + '</time></div><div><b>核验者</b>' + _e(str(rev.get("reviewer") or "—")) + '</div></div>'
            '<h2 id="fv-params">已核实关键参数</h2>' + spec_html +
            '<h2>公开来源与证据</h2><p class="fp-small">证据条目 ' + str(d.get("evidence_count") or 0) + ' 条 · 论文/专利候选：'
            + str(cand.get("publications") or 0) + ' / ' + str(cand.get("patents") or 0) + '（候选，未经人工逐条确认）</p>' + src_html +
            '<h2>核验依据与限制</h2><p class="fp-small">核验依据：' + _e(str(rev.get("basis") or "官方契约 QA 零失败 + 自动质检 draft_passed + 代理核验")) + '</p>' + lim_html +
            '<p><a class="fp-orig" href="' + _e(str(pdf.get("file") or ("/flagship/" + slug + "/report.pdf"))) + '" rel="noopener" aria-label="下载核验版报告 PDF（草稿候选 + FDA 原始文件附录）">下载核验版报告 PDF（草稿候选 + FDA 原始文件附录）↓</a></p>'
            '<p class="fp-small">核验版 PDF：' + str(pdf.get("pages") or 0) + ' 页（候选 ' + str(pdf.get("candidate_pages") or 0) + ' 页 + FDA 原始附录 '
            + str(pdf.get("source_pages") or 0) + ' 页），SHA256 ' + _e(str(pdf.get("sha256") or "")[:16]) + '…；原始文件：'
            + (('<a href="' + _e(str(pdf.get("source_url") or "")) + '" target="_blank" rel="noopener noreferrer">FDA 510(k) Summary ↗</a>') if pdf.get("source_url") else '—') + '</p>'
            + _factory_verified_peers_html(slug, d) +
            '<div class="fp-back-row"><a href="/flagship#factory-verified">← 返回批次核验档案目录</a><a href="/flagship">返回旗舰技术档案</a></div></div>')
    return layout(title=str(d.get("title_zh") or slug) + ' · 旗舰技术档案 · MedRadar', body=body, active='flagship', meta='<meta name="medradar-page" content="flagship-factory-verified">')


def _e(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)

def _clean(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return "；".join(_clean(x) for x in value if x not in (None, ""))
    if isinstance(value, dict):
        return "；".join(f"{k}: {_clean(v)}" for k, v in value.items())
    return str(value)

_TYPE_CN = {
    "official_product_page": "官方产品页", "official_udi_page": "AccessGUDID", "udi_registry": "FDA UDI 注册",
    "premarket_technical_file": "FDA SSED 审评文件", "ifu": "FDA 说明书 IFU", "fda_510k": "FDA 510(k)",
    "fda_pma": "FDA PMA", "fda_recall": "FDA 召回", "recall": "FDA 召回", "pubmed": "PubMed 论文",
    "clinical_trial": "临床试验", "patent": "专利", "company_press_release": "公司公告",
}
_COMPANY_CN = {
    "Boston Scientific Corporation": "波士顿科学 · Boston Scientific",
    "BOSTON SCIENTIFIC CORPORATION": "波士顿科学 · Boston Scientific",
    "Medtronic, Inc.": "美敦力 · Medtronic", "Medtronic": "美敦力 · Medtronic",
    "Abbott": "雅培 · Abbott", "Edwards Lifesciences": "爱德华 · Edwards Lifesciences",
    "GE HealthCare": "GE 医疗 · GE HealthCare", "Philips": "飞利浦 · Philips",
    "Dräger": "德尔格 · Dräger", "Ethicon": "爱惜康 · Ethicon", "Masimo": "Masimo",
}
def _company_label(name) -> str:
    s = str(name or "")
    return _COMPANY_CN.get(s, _COMPANY_CN.get(s.title(), s))

def _src_links(text, data=None) -> str:
    raw = _clean(text)
    urls = {}
    if isinstance(data, dict):
        for s in data.get("sources") or []:
            if isinstance(s, dict) and s.get("id") and str(s.get("url") or "").startswith(("http://", "https://")):
                urls[str(s.get("id"))] = str(s.get("url"))
    parts = re.split(r"(?<![A-Za-z0-9])(S(?:0[1-9]|1[0-9]|2[0-9]))(?![0-9])", raw)
    out = []
    for part in parts:
        if re.fullmatch(r"S(?:0[1-9]|1[0-9]|2[0-9])", part or ""):
            _t = ""
            if isinstance(data, dict):
                for _s in (data.get("sources") or []):
                    if isinstance(_s, dict) and str(_s.get("id")) == str(part):
                        _t = str(_s.get("title") or "")
                        break
            _t = _clean(_t)
            _lbl = (_t[:34] + ("…" if len(_t) > 34 else "")) if _t else "原始来源"
            out.append('<a class="fp-src-ref" href="#src-' + _e(part) + '" title="查看原始来源：' + _e(_t or "来源索引") + '">' + _e(_lbl) + '</a>')
            if part in urls:
                out.append('<a class="fp-src-ref fp-orig-mini" href="' + _e(urls[part]) + '" target="_blank" rel="noopener noreferrer" title="打开原文">↗</a>')
        else:
            out.append(_e(part))
    return "".join(out)

_SLUGS={
 "micra-av2":"02-MICRA-AV2","triclip-g4":"03-TRICLIP-G4","evoque":"04-EVOQUE",
 "voluson-signature-20":"05-VOLUSON-SIGNATURE-20","intellivue-mx850":"06-INTELLIVUE-MX850",
 "evita-v800":"07-EVITA-V800","hugo-ras":"08-HUGO-RAS","harmonic-1100":"09-HARMONIC-1100","masimo-root":"10-MASIMO-ROOT",
 "ge-b125m":"11-GE-B125M","philips-mx430":"12-PHILIPS-MX430","mindray-epm10":"13-MINDRAY-EPM10",
}
try:
    _fleet_index_data = json.loads((_FLEET_DIR / "INDEX.json").read_text(encoding="utf-8"))
    for _fr in (_fleet_index_data.get("rows") or []):
        _fid = str(_fr.get("file") or "")
        _slug = str(_fr.get("slug") or "")
        if _fid and _slug:
            SLUGS.setdefault(_fid, _slug)
            _SLUGS[_slug] = _fid
            _FLEET_IDS.add(_fid)
            _FLEET_ROWS.append(dict(_fr))
except Exception:
    _FLEET_IDS = set()
    _FLEET_ROWS = []
def _quality_gate(data):
    if not isinstance(data, dict): return False, ["data"]
    missing=[]
    if len(data.get("sources") or []) < 20: missing.append("sources<20")
    if len(data.get("specifications") or []) < 8: missing.append("specifications<8")
    if len(data.get("clinical_trials") or []) < 1: missing.append("no clinical_trials")
    if len(data.get("premarket_verification") or []) < 3: missing.append("premarket<3")
    if len(data.get("system_components") or []) < 1: missing.append("no system_components")
    if not data.get("technology_principle"): missing.append("no technology_principle")
    if not (data.get("regulatory") or {}).get("original_approval"): missing.append("no regulatory approval")
    if len(data.get("competitors") or []) < 2: missing.append("competitors<2")
    if not (data.get("literature") or data.get("patent_candidates")): missing.append("no literature/patents")
    if not (data.get("unknowns")): missing.append("no unknowns")
    return len(missing)==0, missing

def _portfolio():
    data = _load("PORTFOLIO") or {}
    rows = [r for r in (data.get("rows") or []) if isinstance(r, dict)]
    # PHASE II: dossiers merged into docs/data/flagship but not listed in PORTFOLIO.json (Kimi 11/12/13)
    # still get an index card and a route — SLUGS is the registry of flagship products. They sit right
    # after the ten curated flagships (not after the 200-row fleet batch), so page 1 of the index shows
    # them instead of burying them on page 9.
    _seen = {str(r.get("file") or "") for r in rows}
    for _fid in SLUGS:
        if _fid not in _seen and _fid not in _FLEET_IDS:
            rows.append({"file": _fid})
            _seen.add(_fid)
    rows.extend(r for r in _FLEET_ROWS if isinstance(r, dict) and str(r.get("file") or "") not in _seen)
    return rows

def _company(data) -> str:
    ident = _identity(data)
    m = ident.get("manufacturer")
    if m:
        return str(m)
    comps = data.get("companies")
    if isinstance(comps, list) and comps:
        return str(comps[0])
    return "—"

def _identity(data):
    return data.get("identity") if isinstance(data.get("identity"), dict) else {}

def _has_full(row) -> bool:
    return row.get("file") == "FARAWAVE-01"

def _status(row):
    fid=str(row.get("file") or "")
    if fid in _FLEET_IDS:
        if str(row.get("status") or "") == "partial":
            return ("批量核验 · 待补证", "fleet_partial")
        return ("已核实基础档案", "basic")
    if _has_full(row):
        return ("完整技术档案 · 部分核验", "published")
    if _is_published_fid(fid):
        return ("已核实基础档案", "basic")
    return ("研究更新中", "research")

def _mini_visual() -> str:
    return '<img class="fp-mini-img" src="/flagship/assets/farawave-31mm-flower.jpg" alt="Boston Scientific FARAWAVE 31 mm 官方产品图（flower 形态）" loading="lazy" decoding="async">'

_OFFICIAL_CARD_IMAGES = {
    "06-INTELLIVUE-MX850": ("/flagship/assets/intellivue-mx850-official.jpg", "Philips IntelliVue MX850 官方产品图"),
    "04-EVOQUE": ("/flagship/assets/evoque-tout.png", "Edwards EVOQUE 官方产品图"),
    "05-VOLUSON-SIGNATURE-20": ("/flagship/assets/voluson-signature-20-hero.png", "GE HealthCare Voluson Signature 20 官方产品图"),
    "02-MICRA-AV2": ("/flagship/assets/micra-av2-official.png", "Medtronic Micra AV2 官方产品图"),
    "08-HUGO-RAS": ("/flagship/assets/hugo-ras-system-numbered.jpg", "Medtronic Hugo RAS 官方系统产品图"),
    "03-TRICLIP-G4": ("/flagship/assets/triclip-g4-ssed-figure1.png", "TriClip G4 SSED Figure 1 监管文件图示（带标注）"),
    "10-MASIMO-ROOT": ("/flagship/assets/masimo-root-manual-cover.png", "Masimo Root 操作手册封面实拍图"),
    "07-EVITA-V800": ("/flagship/assets/evita-v800-official.jpg", "Dräger Evita V800 官方产品图"),
    "09-HARMONIC-1100": ("/flagship/assets/harmonic-1100-official.jpg", "Ethicon HARMONIC 1100 Shears 官方产品图（HAR1136）"),
}

_COVER_PALETTES = [
    ("#071a32", "#0b4aa6", "#9ecbff"),
    ("#052f33", "#0f766e", "#b8efe5"),
    ("#17163f", "#4338ca", "#d0d7ff"),
    ("#0e2438", "#1e5a8a", "#bfe3ff"),
]

def _escape_cover(value):
    return html.escape("" if value is None else str(value), quote=True)

def _cover_clean(value, limit):
    s = " ".join(str(value or "").replace("®", "").replace("™", "").split())
    s = re.sub(r"\s*医疗器械技术档案$", "", s).strip()
    if len(s) > limit:
        s = s[: limit - 1].rstrip(" -·,;:") + "…"
    return s

def _cover_wrap(text, width=19, max_lines=2):
    s = " ".join(str(text or "").split())
    if not s:
        return [""]
    lines = []
    rest = s
    while rest and len(lines) < max_lines:
        if len(rest) <= width:
            lines.append(rest)
            rest = ""
            break
        cut = rest.rfind(" ", 0, width + 1)
        if cut < width // 2:
            cut = width
        lines.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip()
    if rest and lines:
        last = lines[-1]
        lines[-1] = (last[:-1].rstrip() if len(last) >= width else last) + "…"
    return lines or [""]

def _cover_monogram(title, company):
    base = str(company or title or "MedRadar")
    stop = {"inc", "llc", "ltd", "gmbh", "co", "corp", "corporation", "medical", "technology", "technologies", "the", "and", "group", "healthcare", "health"}
    parts = [p for p in re.split(r"[^A-Za-z0-9\u4e00-\u9fff]+", base) if p and p.lower() not in stop]
    if parts:
        p = parts[0]
        return p[:2].upper() if re.match(r"^[A-Za-z0-9]", p) else p[:2]
    return "MD"

def _cover_info(name):
    """Return cover metadata for verified/fleet/original dossiers; never invent facts."""
    name = str(name or "")
    v = _factory_verified(name)
    if isinstance(v, dict):
        idn = v.get("identity") or {}
        bits = []
        if idn.get("k_number"):
            _kn = str(idn.get("k_number")).strip()
            bits.append(_kn if _kn.upper().startswith("K") else "K " + _kn)
        if idn.get("udi_di"):
            bits.append("UDI " + str(idn.get("udi_di")))
        return {"key": name, "title": v.get("title_zh") or name, "company": idn.get("manufacturer") or "", "meta": " · ".join(bits), "badge": "批次核验档案 · 代理核验"}
    row = None
    for r in _FLEET_ROWS:
        if str(r.get("file") or "") == name or str(r.get("slug") or "") == name:
            row = r
            break
    fid = str((row or {}).get("file") or name)
    if row is None and name in SLUGS:
        fid = name
    elif row is None:
        for k, v2 in SLUGS.items():
            if v2 == name:
                fid = k
                break
    data = _load(fid) if fid else None
    if not isinstance(data, dict) and row is None:
        return {"key": name, "title": name.replace("-", " "), "company": "", "meta": "", "badge": "旗舰技术档案"}
    ident = _identity(data) if isinstance(data, dict) else {}
    company = ""
    try:
        company = _company(data) if isinstance(data, dict) else ""
    except Exception:
        company = ""
    if not company or company == "—":
        company = str(ident.get("manufacturer") or "")
    bits = []
    kk = _clean(ident.get("k_numbers") or ident.get("k_number") or "")
    if kk:
        kk = _cover_clean(kk, 34)
        if kk and kk != "—":
            bits.append(("K " + kk) if not kk.startswith("K") else kk)
    udi = _clean(ident.get("udi_di") or "")
    if udi:
        bits.append("UDI " + _cover_clean(udi, 28))
    status = "批量核验 · 待补证" if str((data or {}).get("fleet_status") or "") == "partial" else "已核实基础档案"
    title = (row or {}).get("title_zh") or (data or {}).get("title_zh") or name
    return {"key": name, "title": title, "company": company, "meta": " · ".join(bits), "badge": status}

def _cover_svg(info):
    info = info if isinstance(info, dict) else {}
    title = _cover_clean(info.get("title") or info.get("key") or "技术档案", 38)
    company = _cover_clean(info.get("company") or "", 42)
    meta = _cover_clean(info.get("meta") or "", 50)
    badge = _cover_clean(info.get("badge") or "技术档案", 28)
    mono = _escape_cover(_cover_monogram(title, company))
    lines = [_escape_cover(x) for x in _cover_wrap(title, 18, 2)]
    b1, b2, accent = _COVER_PALETTES[sum(ord(c) for c in str(info.get("key") or title)) % len(_COVER_PALETTES)]
    title_y = 106 if len(lines) == 1 else 88
    title_svg = "".join(f'<text x="32" y="{title_y + i * 34}" fill="#ffffff" font-size="27" font-weight="700">{line}</text>' for i, line in enumerate(lines))
    company_y = title_y + 34 * len(lines) - 4
    meta_y = company_y + 24
    aria = _escape_cover(f"{title} 技术档案封面（非官方产品照片，官方产品图待补）")
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="240" viewBox="0 0 640 240" role="img" aria-label="' + aria + '" style="font-family:Segoe UI,PingFang SC,Hiragino Sans GB,Microsoft YaHei,sans-serif">'
        '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="' + b1 + '"/><stop offset="1" stop-color="' + b2 + '"/></linearGradient></defs>'
        '<rect width="640" height="240" fill="url(#g)"/><g opacity=".13" stroke="' + accent + '" stroke-width="1" fill="none"><path d="M0 60h640M0 120h640M0 180h640M160 0v240M320 0v240M480 0v240"/></g>'
        '<circle cx="566" cy="38" r="150" fill="' + accent + '" opacity=".10"/><text x="606" y="206" text-anchor="end" font-size="150" font-weight="800" fill="' + accent + '" opacity=".20">' + mono + '</text>'
        '<text x="32" y="30" fill="' + accent + '" font-size="12" font-weight="700" letter-spacing="2">MEDRADAR INTELLIGENCE</text>'
        '<text x="608" y="30" text-anchor="end" fill="#e6f0ff" font-size="11">' + _escape_cover(badge) + '</text>'
        + title_svg +
        '<text x="32" y="' + str(company_y) + '" fill="#d9e8ff" font-size="14" font-weight="600">' + _escape_cover(company or "—") + '</text>'
        '<text x="32" y="' + str(meta_y) + '" fill="#a9c3e4" font-size="11" font-family="ui-monospace,Consolas,monospace">' + _escape_cover(meta) + '</text>'
        '<text x="32" y="224" fill="' + accent + '" font-size="10" opacity=".9">技术档案封面 · 非官方产品照片 · 官方产品图待补</text>'
        '</svg>'
    )

def _cover_img(name, title="", *, css="fp-cover-img", loading="lazy"):
    info = _cover_info(name)
    label = title or info.get("title") or name
    alt = _cover_clean(label, 70) + " 技术档案封面（非官方产品照片，官方产品图待补）"
    return '<img class="' + _escape_cover(css) + '" src="/flagship/assets/cover/' + _escape_cover(name) + '.svg" alt="' + _escape_cover(alt) + '" loading="' + _escape_cover(loading) + '" decoding="async">'

_VERIFIED_OFFICIAL_IMAGES = {
    "uangio-aviva-cx-k253726": {
        "src": "/flagship/assets/uangio-aviva-cx-official.png",
        "alt": "uAngio AVIVA CX 官方产品图",
        "caption": "官方产品图：uAngio AVIVA CX。来源：United Imaging 官方产品页（原图未修改）。",
        "page": "https://global.united-imaging.com/en/product-service/products/dsa/uangio-aviva",
        "file": "docs/flagship-factory/uangio-aviva-cx-k253726/assets/uangio-aviva-cx-official.png",
    },
    "symbia-pro-specta-q3-11364751-k261315": {
        "src": "/flagship/assets/symbia-pro-specta-official.jpg",
        "alt": "Siemens Healthineers Symbia Pro.specta SPECT/CT 官方产品图",
        "caption": "官方产品图：Siemens Healthineers Symbia Pro.specta SPECT/CT。来源：Siemens Healthineers 官方产品页（原图未修改）。",
        "page": "https://www.siemens-healthineers.com/molecular-imaging/spect-ct-scanners/symbia-prospecta",
        "file": "docs/flagship-factory/symbia-pro-specta-q3-11364751-k261315/assets/symbia-pro-specta-official.jpg",
    },
    "septalign-spln001-k260620": {
        "src": "/flagship/assets/septalign-product-thumbnail-official.png",
        "alt": "Spirair SeptAlign 官方产品图",
        "caption": "官方产品图：Spirair SeptAlign。来源：Spirair 官方站点（原图未修改）。",
        "page": "https://spirair.com/",
        "file": "docs/flagship-factory/septalign-spln001-k260620/assets/septalign-product-thumbnail-official.png",
    },
    "northstar-mapping-map01-or-map01-k261119": {
        "src": "/flagship/assets/northstar-official.jpg",
        "alt": "Imricor NorthStar Mapping System 官方产品图",
        "caption": "官方产品图：Imricor NorthStar Mapping System。来源：Imricor 官方发布页（原图未修改）。",
        "page": "https://imricor.com/blog/2026/04/23/northstar-mapping-system-now-commercially-available-in-the-united-states/",
        "file": "docs/flagship-factory/northstar-mapping-map01-or-map01-k261119/assets/northstar-official.jpg",
    },
    "access-nt-probnp-k262109": {
        "src": "/flagship/assets/access-bnp-nt-probnp-official.jpg",
        "alt": "Beckman Coulter Access BNP & NT-proBNP 官方产品图",
        "caption": "官方产品图：Beckman Coulter Access BNP & NT-proBNP Immunoassays。来源：Beckman Coulter 官方产品页（原图未修改）。",
        "page": "https://www.beckmancoulter.com/en/Products/Immunoassay/Access-BNP",
        "file": "docs/flagship-factory/access-nt-probnp-k262109/assets/access-bnp-nt-probnp-official.jpg",
    },
    "dynamis-robotic-surgical-k260369": {
        "src": "/flagship/assets/dynamis-official.png",
        "alt": "LEM Surgical Dynamis 机器人手术系统官方产品图",
        "caption": "官方产品图：LEM Surgical Dynamis 机器人手术系统。来源：LEM Surgical 官方网站（原图未修改）。",
        "page": "https://www.lemsurgical.com/",
        "file": "docs/flagship-factory/dynamis-robotic-surgical-k260369/assets/dynamis-official.png",
    },
    "acist-pro-diagnostic-019304-processing-k252653": {
        "src": "/flagship/assets/acist-pro-official.png",
        "alt": "ACIST Pro Diagnostic System 官方产品图",
        "caption": "官方产品图：ACIST Pro Diagnostic System。来源：ACIST 官方产品页（原图未修改）。",
        "page": "https://acist.es/acist-pro/",
        "file": "docs/flagship-factory/acist-pro-diagnostic-019304-processing-k252653/assets/acist-pro-official.png",
    },
    "memo-4d-curve-semirigid-mitral-k261707": {
        "src": "/flagship/assets/memo4d-official.png",
        "alt": "Corcym Memo 4D 半刚性二尖瓣成形环官方产品图",
        "caption": "官方产品图：Corcym Memo 4D Semi-Rigid Annuloplasty Ring。来源：Corcym 官方产品页（原图未修改）。",
        "page": "https://www.corcym.com/devices/mitral/US/memo4d",
        "file": "docs/flagship-factory/memo-4d-curve-semirigid-mitral-k261707/assets/memo4d-official.png",
    },
    "medical-monitor-40ht513d-k261213": {
        "src": "/flagship/assets/lg-40ht513d-official.jpg",
        "alt": "LG 40HT513D 40 英寸诊断显示器官方产品图",
        "caption": "官方产品图：LG 40HT513D 40 英寸诊断显示器。来源：LG 官方新闻稿（原图未修改）。",
        "page": "https://www.lg.com/hr/o-lg/objave-za-tisak/LG-Electronics-predstavio-40-incni-zakrivljeni-ultrasiroki-dijagnosticki-monitor-s-odobrenjem-FDA-a",
        "file": "docs/flagship-factory/medical-monitor-40ht513d-k261213/assets/lg-40ht513d-official.jpg",
    },
    "mobilelink-acetabular-cup-40mm-id-k261009": {
        "src": "/flagship/assets/mobilelink-official.png",
        "alt": "LINK MobileLink Acetabular Cup System 官方产品图",
        "caption": "官方产品图：LINK MobileLink Acetabular Cup System。来源：LINK 官方产品页（原图未修改）。",
        "page": "https://www.link-ortho.com/products/mobilelink",
        "file": "docs/flagship-factory/mobilelink-acetabular-cup-40mm-id-k261009/assets/mobilelink-official.png",
    },
    "jada-jada-2002-k253642": {
        "src": "/flagship/assets/jada-system-official-ifu-diagram.jpg",
        "alt": "JADA System 官方产品结构示意图（IFU）",
        "caption": "官方产品结构示意图：JADA System（来源：Organon 官方 IFU，原图未修改，非产品照片）。",
        "page": "https://organonpro.com/en-au/wp-content/uploads/sites/2/2025/03/Jada-system-instructions-for-use.pdf",
        "file": "docs/flagship-factory/jada-jada-2002-k253642/assets/jada-system-official-ifu-diagram.jpg",
    },
    "millipede88-access-catheter-k253901": {
        "src": "/flagship/assets/millipede-088-official-ifu-schematic.png",
        "alt": "Perfuze Millipede 088 Access Catheter 官方产品结构示意图（IFU）",
        "caption": "官方产品结构示意图：Perfuze Millipede 088 Access Catheter（来源：Perfuze 官方 IFU Figure 1，原图未修改，非产品照片）。",
        "page": "https://www.perfuze.com/uploads/documents/Millipede_088_Access_Catheter_Instructions_for_Use.pdf",
        "file": "docs/flagship-factory/millipede88-access-catheter-k253901/assets/millipede-088-official-ifu-schematic.png",
    },
    "cochlear-osia-3-i-sound-k260902": {
        "src": "/flagship/assets/cochlear-osia-3-sound-processor-official.png",
        "alt": "Cochlear Osia 3 Sound Processor 官方产品图",
        "caption": "官方产品图：Cochlear Osia 3 Sound Processor。来源：Cochlear 官方产品页（原图未修改）。",
        "page": "https://www.cochlear.com/us/en/professionals/products-and-candidacy/cochlear-osia-system/sound-processor",
        "file": "docs/flagship-factory/cochlear-osia-3-i-sound-k260902/assets/cochlear-osia-3-sound-processor-official.png",
    },
}

def _fleet_media_index(slug: str):
    key = "fleet-media:" + str(slug)
    if key in _CACHE:
        return _CACHE[key]
    try:
        p = _fleet_dir() / "flagship-fleet" / str(slug) / "media-index.json"
    except Exception:
        p = None
    if p is None or not p.is_file():
        # fleet artifact dir is docs/flagship-fleet, while _fleet_dir() is docs/data/flagship-fleet
        try:
            p = _repo_root() / "docs" / "flagship-fleet" / str(slug) / "media-index.json"
        except Exception:
            p = None
    val = None
    if p is not None and p.is_file():
        try:
            val = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            val = None
    _CACHE[key] = val
    return val

def _fleet_media_visual(slug: str, *, detail: bool = False):
    idx = _fleet_media_index(slug)
    if not isinstance(idx, dict):
        return None
    if str(idx.get("status") or "") not in ("official_image_found", "regulatory_image_found"):
        return None
    for im in (idx.get("images") or []):
        if not isinstance(im, dict):
            continue
        rel = str(im.get("file") or "").strip()
        if not rel:
            continue
        fp = _repo_root() / "docs" / "flagship-fleet" / str(slug) / rel
        if not fp.is_file():
            continue
        name = Path(rel).name
        src = "/flagship/assets/media/" + str(slug) + "/" + name
        alt = str(im.get("alt_zh") or im.get("caption_zh") or (slug + " 官方产品图"))
        cap = str(im.get("caption_zh") or "官方产品图")
        page = str(im.get("source_page") or im.get("source_url") or "")
        if detail:
            # PHASE II: a handful of fleet media indexes carry two approved images — show both (main + thumbs)
            # instead of silently dropping the second one.
            thumbs = []
            for _im in (idx.get("images") or []):
                _rel = str((_im or {}).get("file") or "").strip() if isinstance(_im, dict) else ""
                if not _rel or _rel == rel:
                    continue
                if not (_repo_root() / "docs" / "flagship-fleet" / str(slug) / _rel).is_file():
                    continue
                _name = Path(_rel).name
                thumbs.append('<img src="/flagship/assets/media/' + _e(str(slug)) + '/' + _e(_name) + '" alt="' + _e(str(im.get("alt_zh") or im.get("caption_zh") or (_name + " 官方图"))) + '" loading="lazy" decoding="async" style="height:56px;width:auto;border:1px solid #d7e3f2;border-radius:3px;margin:6px 6px 0 0">')
            _gal = ('<div class="fp-gallery-thumbs">' + "".join(thumbs) + '</div>') if thumbs else ''
            return ('<div class="fv-cover fv-official"><img class="fp-detail-cover fp-official-cover" src="' + _e(src) + '" alt="' + _e(alt) + '" loading="eager" decoding="async">' + _gal + '<p class="fp-small fv-cover-caption">' + _e(cap) + (' <a href="' + _e(page) + '" target="_blank" rel="noopener noreferrer">官方来源 ↗</a>' if page else '') + '</p></div>')
        return '<img class="fp-cover-img fp-official-card" src="' + _e(src) + '" alt="' + _e(alt) + '" loading="lazy" decoding="async">'
    return None

def _verified_visual(slug, title="", *, detail=False):
    media = _fleet_media_visual(str(slug), detail=detail)
    if media:
        return media
    item = _VERIFIED_OFFICIAL_IMAGES.get(str(slug))
    if isinstance(item, dict):
        if detail:
            return ('<div class="fv-cover fv-official"><img class="fp-detail-cover fp-official-cover" src="' + _e(item["src"]) + '" alt="' + _e(item["alt"]) + '" loading="eager" decoding="async"><p class="fp-small fv-cover-caption">' + _e(item.get("caption") or "") + ' <a href="' + _e(item.get("page") or "") + '" target="_blank" rel="noopener noreferrer">官方产品页 ↗</a></p></div>')
        return '<img class="fp-cover-img fp-official-card" src="' + _e(item["src"]) + '" alt="' + _e(item["alt"]) + '" loading="lazy" decoding="async">'
    if detail:
        return '<div class="fv-cover">' + _cover_img(slug, title, css="fp-detail-cover", loading="eager") + '</div>'
    return _cover_img(slug, title, loading="lazy")

def _card_visual(fid: str, slug: str = "", title: str = "") -> str:
    if fid == "FARAWAVE-01":
        return _mini_visual()
    item = _OFFICIAL_CARD_IMAGES.get(fid)
    if item:
        src, alt = item
        return '<img class="fp-mini-img" src="' + _e(src) + '" alt="' + _e(alt) + '" loading="lazy" decoding="async">'
    # PHASE II (2026-12-23, Founder report "旗舰还是没有图片"): the fleet batch media index carries approved
    # official/regulatory images for 25 of the 200 products, but the index card never consulted it — every
    # fleet card fell through to the SVG placeholder. _fleet_media_visual() only returns images whose status
    # is official_image_found / regulatory_image_found and whose file exists; no-figure products keep the
    # honest 「非官方产品照片 · 官方产品图待补」 cover.
    if slug:
        media = _fleet_media_visual(slug)
        if media:
            return media
    return _cover_img(slug or fid, title or fid, loading="lazy")

def _company_alias_text(*parts: object) -> str:
    """Chinese company names for an English manufacturer label (飞利浦 ↔ Philips), from the shared alias table."""
    blob = " ".join(str(p or "") for p in parts).lower()
    out: list[str] = []
    try:
        from .aliases import ALIASES
        for cn, search_as, en in ALIASES:
            if (search_as and search_as.lower() in blob) or (en and en.lower() in blob):
                if cn not in out:
                    out.append(cn)
    except Exception:  # noqa: BLE001 - alias table is additive
        pass
    return " ".join(out)


def _index_cards(rows, focus="", cat=""):
    q = (focus or "").strip().lower()
    cat = (cat or "").strip()
    cards = []
    for r in rows:
        fid = str(r.get("file") or "")
        slug = SLUGS.get(fid, "")
        data = _load(fid) or {}
        pkg = _pkg(fid) or {}
        ident = _identity(data) if isinstance(data, dict) else {}
        if not ident and isinstance(pkg.get("identity"), dict):
            ident = pkg.get("identity") or {}
        company = _company_label(_company(data) if isinstance(data, dict) and _company(data) != "—" else ident.get("manufacturer"))
        category = category_for(fid, ident)
        title = str(r.get("title_zh") or data.get("title_zh") or pkg.get("title_zh") or r.get("title") or fid)
        title_en = str(data.get("title_en") or pkg.get("title_en") or "")
        hay = " ".join([title, title_en, fid, slug, company, category, _g_model_text(ident), _clean(ident.get("udi_di") or ident.get("udi_dis") or ""), _clean(ident.get("k_numbers") or ident.get("k_number") or ident.get("pma") or ""), str(pkg.get("executive_summary_zh") or "")]).lower()
        hay = (hay + " " + _company_alias_text(title, title_en, company, category)).lower()
        if q and q not in hay:
            continue
        if cat and cat not in ("全部", "all") and category != cat:
            continue
        status, st = _status(r)
        published = st in ("published", "basic", "fleet_partial")
        if st == "published":
            tag = '<span class="fp-tag fp-tag--live">完整技术档案</span>'
            link = '<a class="fp-card-link" href="/flagship/' + _e(slug) + '">进入完整技术档案 →</a>'
            cls = "fp-card fp-card--featured"
        elif st == "basic":
            tag = '<span class="fp-tag fp-tag--basic">已核实基础档案</span>'
            link = '<a class="fp-card-link" href="/flagship/' + _e(slug) + '">进入技术档案 →</a>'
            cls = "fp-card fp-card--featured"
        elif st == "fleet_partial":
            tag = '<span class="fp-tag">批量核验 · 待补证</span>'
            link = '<a class="fp-card-link" href="/flagship/' + _e(slug) + '">进入基础档案 →</a>'
            cls = "fp-card"
        else:
            tag = '<span class="fp-tag">研究更新中</span>'
            link = '<span class="fp-card-link fp-card-link--muted">尚未发布公开产品页</span>'
            cls = "fp-card fp-card--pending"
        # PHASE II (research handoff): the fleet batch is an L1 automatic draft, never framed as expert-reviewed.
        # The existing status tag keeps its wording (tests pin it); the level badge is added beside it.
        if fid in _FLEET_IDS:
            tag += '<span class="fp-tag">L1 · 自动核验草稿（未人工复核）</span>'
        visual = _card_visual(fid, slug=slug, title=title)
        model_txt = _g_model_text(ident)
        reg_txt = _clean(ident.get("k_numbers") or ident.get("k_number") or ident.get("pma") or "—")
        if isinstance(ident.get("k_numbers"), list) and ident.get("k_numbers") and isinstance(ident.get("k_numbers")[0], dict):
            reg_txt = " / ".join(str(x.get("k") or "") for x in ident.get("k_numbers") if isinstance(x, dict) and x.get("k"))
        summary = _g_clip(pkg.get("executive_summary_zh") or title_en or "—", 108)
        facts = []
        for kp in (pkg.get("key_parameters") or [])[:3]:
            if isinstance(kp, dict):
                facts.append('<li><b>' + _e(_g_clip(kp.get("parameter") or "参数", 22)) + '</b>：' + _e(_g_clip(kp.get("value") or "—", 62)) + '</li>')
        facts_html = ('<ul class="fp-card-facts">' + "".join(facts) + '</ul>') if facts else ""
        n_src = len(data.get("sources") or []) if isinstance(data, dict) else int(r.get("sources") or 0)
        date_txt = str(pkg.get("generated_at") or data.get("generated_at") or "")[:10]
        focus_cls = " fp-card--focus" if q and (q in title.lower() or q in fid.lower() or q in slug.lower()) else ""
        cards.append(f"""<article class="{cls}{focus_cls}">
  <div class="fp-card-visual">{visual}</div>
  <div class="fp-card-body">
    <div class="fp-card-top"><span class="fp-company">{_e(company or "—")} · {_e(category)}</span>{tag}</div>
    <h2>{_e(title)}</h2>
    <p class="fp-card-sub">{_e(title_en)}</p>
    <p class="fp-card-summary">{_e(summary)}</p>
    {facts_html}
    <p class="fp-card-meta">{_e(model_txt)} · {_e(_g_clip(reg_txt, 60))}</p>
    <p class="fp-card-source">来源 {n_src} 条 · 核验 {_e(date_txt or "—")}</p>
    <div class="fp-card-foot">{link}</div>
  </div>
</article>""")
    if not cards:
        return '<div class="fp-focusbox" style="margin:0">未找到匹配的旗舰产品。请尝试中文/英文产品名、制造商、型号、UDI 或监管编号；或清除领域筛选。</div>'
    return "".join(cards)

PAGE_CSS = """
.fp{--fp-bg:#f6f9ff;--fp-card:#ffffff;--fp-ink:#0b2545;--fp-muted:#5c7189;--fp-line:#d7e3f2;--fp-accent:#0b5fd1;--fp-warm:#b45309;background:var(--fp-bg);color:var(--fp-ink);border:1px solid var(--fp-line);border-radius:8px;margin:18px 0 40px;overflow:hidden;font-family:"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}
.fp *{box-sizing:border-box}.fp a{color:var(--fp-accent)}.fp a:hover{text-decoration:underline}
.fp-hero{padding:34px 40px 26px;border-bottom:1px solid var(--fp-line);background:linear-gradient(180deg,#ffffff,#f6f9ff)}
.fp-eyebrow{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--fp-muted);font-weight:700}
.fp h1{font-size:clamp(30px,4.6vw,58px);line-height:1.1;letter-spacing:-.03em;margin:12px 0 12px;max-width:20ch;font-weight:700;color:var(--fp-ink)}
.fp-sub{font-size:16px;line-height:1.7;color:var(--fp-muted);max-width:78ch;margin:0}
.fp-chips{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 0}
.fp-chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--fp-line);background:#fff;padding:5px 10px;border-radius:999px;font-size:12px;color:var(--fp-ink);text-decoration:none}
.fp-chip b{font-weight:700}.fp-chip--accent{border-color:var(--fp-accent);color:var(--fp-accent)}
.fp-actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px}.fp-btn{display:inline-flex;align-items:center;min-height:42px;padding:8px 14px;border:1px solid var(--fp-ink);background:var(--fp-ink);color:#fff!important;text-decoration:none;font-weight:700;font-size:14px}.fp-btn--ghost{background:transparent;color:var(--fp-ink)!important}.fp-btn:hover{text-decoration:none;opacity:.9}
.fp-layout{display:grid;grid-template-columns:220px minmax(0,1fr);gap:0;align-items:start}.fp-side{position:sticky;top:12px;padding:22px 18px;border-right:1px solid var(--fp-line);font-size:13px}.fp-side b{display:block;font-size:11px;letter-spacing:.1em;color:var(--fp-muted);margin-bottom:10px}.fp-side a{display:block;padding:6px 8px;color:var(--fp-ink);text-decoration:none;border-left:2px solid transparent}.fp-side a:hover{border-color:var(--fp-accent);background:#eef4fc}.fp-main{min-width:0;padding:6px 34px 36px}.fp-section{padding:28px 0;border-bottom:1px solid var(--fp-line);scroll-margin-top:16px}.fp-section:last-child{border-bottom:0}.fp-kicker{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--fp-muted);font-weight:700}.fp h2{font-size:24px;line-height:1.25;letter-spacing:-.02em;margin:6px 0 14px}.fp h3{font-size:16px;margin:18px 0 8px}.fp p{line-height:1.72}.fp-muted{color:var(--fp-muted)}.fp-small{font-size:12px;color:var(--fp-muted)}
.fp-visual{position:relative;border:1px solid var(--fp-line);background:#fff;border-radius:4px;padding:14px;margin:16px 0}.fp-visual svg{display:block;width:100%;height:auto;max-height:390px}.fp-visual-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px}.fp-toggle{min-height:36px;padding:5px 12px;border:1px solid var(--fp-line);background:#fff;color:var(--fp-ink);cursor:pointer;font:inherit;font-size:12px}.fp-toggle[aria-pressed="true"]{background:var(--fp-accent);border-color:var(--fp-accent);color:#fff}.fp-note{font-size:12px;color:var(--fp-muted);margin:8px 0 0}.fp-comp-list{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.fp-comp{border:1px solid var(--fp-line);background:#fff;padding:4px 9px;border-radius:999px;font-size:12px;cursor:pointer;font:inherit}.fp-comp:focus-visible,.fp-toggle:focus-visible{outline:2px solid var(--fp-accent);outline-offset:2px}
.fp-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.fp-card{border:1px solid var(--fp-line);background:var(--fp-card);padding:16px;border-radius:4px}.fp-card h3{margin:0 0 6px;font-size:15px}.fp-card p{margin:0 0 6px;font-size:13px}.fp-card .fp-small{margin:0}
.fp-id{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border:1px solid var(--fp-line);background:#fff}.fp-id div{padding:12px 14px;border-bottom:1px solid var(--fp-line);min-width:0}.fp-id div:nth-child(odd){border-right:1px solid var(--fp-line)}.fp-id dt{font-size:11px;letter-spacing:.06em;color:var(--fp-muted);text-transform:uppercase}.fp-id dd{margin:4px 0 0;font-size:14px;font-weight:600;overflow-wrap:anywhere}.fp-id a{font-weight:600}
.fp-table-wrap{overflow-x:auto;border:1px solid var(--fp-line);background:#fff;border-radius:4px}.fp-table{width:100%;border-collapse:collapse;min-width:720px;font-size:13px;line-height:1.55}.fp-table th{text-align:left;background:#eef4fc;font-size:11px;letter-spacing:.04em;padding:10px 10px;border-bottom:1px solid var(--fp-line);white-space:nowrap}.fp-table td{padding:10px 10px;border-bottom:1px solid #e3edf9;vertical-align:top}.fp-table tr:last-child td{border-bottom:0}.fp-table td.v{font-weight:700;color:var(--fp-ink);min-width:130px}.fp-table .fp-src-ref{display:inline-block;margin:0 1px;font-family:ui-monospace,Consolas,monospace;font-size:12px}
.fp-fact summary{cursor:pointer;list-style:none;display:block}.fp-fact summary::-webkit-details-marker{display:none}.fp-fact summary::after{content:"＋ 查看证据";display:block;margin-top:5px;font-size:11px;color:var(--fp-accent);font-weight:600}.fp-fact[open] summary::after{content:"－ 收起证据"}.fp-fact-body{margin-top:8px;padding:10px 12px;border-left:3px solid var(--fp-accent);background:#f0f6ff;font-size:12px;line-height:1.65;color:var(--fp-muted)}.fp-fact-body b{color:var(--fp-ink)}
.fp-timeline{position:relative;margin:8px 0 0;padding:0;list-style:none}.fp-timeline li{display:grid;grid-template-columns:112px minmax(0,1fr);gap:14px;padding:12px 0;border-top:1px solid var(--fp-line);font-size:14px}.fp-timeline time{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--fp-muted)}.fp-timeline b{display:block;font-size:14px}.fp-timeline p{margin:3px 0 0;font-size:13px;color:var(--fp-muted)}
.fp-src-list{display:grid;gap:8px}.fp-src-item{border:1px solid var(--fp-line);background:#fff;border-radius:4px;padding:12px 14px;scroll-margin-top:60px}.fp-src-item summary{cursor:pointer;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.fp-src-id{font-family:ui-monospace,Consolas,monospace;font-weight:700;color:var(--fp-accent)}.fp-src-title{font-weight:600;font-size:14px}.fp-src-meta{font-size:12px;color:var(--fp-muted)}.fp-src-body{padding-top:10px;margin-top:8px;border-top:1px solid var(--fp-line);font-size:13px;line-height:1.65}.fp-grade{display:inline-block;border:1px solid var(--fp-line);border-radius:3px;padding:1px 6px;font-size:11px;font-weight:700}.fp-grade--a{background:#e3f1ff;border-color:#9cc4ef}.fp-grade--b{background:#fff5e6;border-color:#e7c88c}.fp-grade--c{background:#f3f7fd}.fp-grade--unknown{background:#fff1e8;border-color:#e9b79c}
.fp-alert{border:1px solid #e8c2a8;background:#fff6ef;padding:14px 16px;border-radius:4px;font-size:13px;line-height:1.65}.fp-alert b{color:var(--fp-warm)}.fp-unknowns li{margin:0 0 7px;line-height:1.6;font-size:13px}.fp-refs a{word-break:break-word}
.fp-index-head{padding:32px 40px 24px;border-bottom:1px solid var(--fp-line);background:linear-gradient(180deg,#ffffff,#f6f9ff)}.fp-index-head h1{max-width:24ch}.fp-index-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;padding:26px 40px 36px}.fp-card{display:flex;flex-direction:column;min-width:0}.fp-card--featured{border-color:var(--fp-accent);box-shadow:0 4px 18px rgba(11,95,209,.08)}.fp-card--focus{outline:2px solid var(--fp-accent);outline-offset:2px}.fp-card-visual{height:122px;display:flex;align-items:center;justify-content:center;background:#eef5ff;border-bottom:1px solid var(--fp-line);color:var(--fp-accent)}.fp-mini{width:100%;height:118px}.fp-placeholder{font-size:12px;letter-spacing:.08em;color:var(--fp-muted);text-align:center;line-height:1.6}.fp-card-body{padding:16px}.fp-card-top{display:flex;justify-content:space-between;gap:8px;align-items:center;font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:var(--fp-muted)}.fp-company{font-weight:700}.fp-tag{display:inline-block;border:1px solid var(--fp-line);border-radius:999px;padding:2px 7px;font-size:11px;color:var(--fp-muted);white-space:nowrap}.fp-tag--live{border-color:#8fbde6;color:var(--fp-accent);background:#eef6ff}.fp-card h2{font-size:19px;line-height:1.3;margin:10px 0 8px;max-width:none}.fp-card-meta{font-size:12px;color:var(--fp-muted);font-family:ui-monospace,Consolas,monospace;margin:0 0 8px}.fp-card-source{font-size:12px;color:var(--fp-muted);margin:0 0 10px}.fp-meter{height:4px;background:#e3edf9;overflow:hidden;margin:0 0 14px}.fp-meter span{display:block;height:100%;background:var(--fp-accent)}.fp-card-link{font-weight:700;font-size:13px;text-decoration:none}.fp-card-link--muted{color:var(--fp-muted);font-weight:500}.fp-focusbox{margin:0 40px;border:1px solid var(--fp-line);background:#fff;padding:14px 16px;font-size:13px;line-height:1.7}.fp-focusbox b{color:var(--fp-accent)}.fp-index-search{display:flex;gap:8px;max-width:600px;margin-top:18px}.fp-index-search input{flex:1;min-width:0;min-height:44px;border:1px solid var(--fp-line);padding:8px 12px;font:inherit;background:#fff}.fp-index-search button{min-height:44px;padding:8px 16px;border:1px solid var(--fp-accent);background:var(--fp-accent);color:#fff;font:inherit;font-weight:700;cursor:pointer}
.fp-mobile-toc{display:none;margin:12px 0;border:1px solid var(--fp-line);background:#fff}.fp-mobile-toc summary{padding:12px 14px;cursor:pointer;font-weight:700}.fp-mobile-toc a{display:block;padding:8px 14px;border-top:1px solid var(--fp-line);text-decoration:none}
.fp-print{display:inline-flex}.fp-json{font-family:ui-monospace,Consolas,monospace;font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere}
.fp-mode{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px;align-items:center}.fp-mode span{font-size:11px;color:var(--fp-muted);letter-spacing:.06em}.fp-mode button{min-height:34px;padding:4px 10px;border:1px solid var(--fp-line);background:#fff;color:var(--fp-ink);font:inherit;font-size:12px;cursor:pointer}.fp-mode button[aria-pressed="true"]{background:var(--fp-accent);border-color:var(--fp-accent);color:#fff}.fp-filter{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 14px}.fp-filter button{min-height:34px;padding:4px 10px;border:1px solid var(--fp-line);background:#fff;color:var(--fp-ink);font:inherit;font-size:12px;cursor:pointer}.fp-filter button[aria-pressed="true"]{background:var(--fp-accent);border-color:var(--fp-accent);color:#fff}.fp-filter-count{font-size:12px;color:var(--fp-muted);align-self:center;margin-left:4px}.fp-photo{margin:0;border:1px solid var(--fp-line);background:#fff;border-radius:4px;overflow:hidden}.fp-photo img{display:block;width:100%;height:auto;object-fit:contain;background:#f7f7f7}.fp-photo figcaption{font-size:12px;line-height:1.55;color:var(--fp-muted);padding:10px 12px}.fp-mini-img{width:100%;height:100%;object-fit:contain;background:#fff}.fp-orig{display:inline-flex;align-items:center;min-height:32px;padding:4px 10px;border:1px solid var(--fp-accent);background:#fff;color:var(--fp-accent);font-weight:700;font-size:12px;text-decoration:none;border-radius:3px;cursor:pointer}.fp-orig:hover{background:var(--fp-accent);color:#fff!important}.fp-url{word-break:break-all;font-family:ui-monospace,Consolas,monospace}.fp-orig-mini{font-weight:700}.fp-btn{white-space:normal;text-align:left}.fp-hero--product h1{font-size:clamp(25px,3.4vw,42px);max-width:24ch;margin:6px 0 8px}
.fp-hero-grid{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(280px,.82fr);gap:30px;align-items:start}
.fp-hero-company{font-size:13px;font-weight:700;letter-spacing:.04em;color:var(--fp-accent);margin:0 0 2px}
.fp-hero-one{font-size:15px;line-height:1.65;color:var(--fp-ink);margin:6px 0 14px;max-width:60ch}
.fp-keygrid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin:14px 0 16px}
.fp-stat{border-top:2px solid var(--fp-accent);padding:8px 10px;background:#fff;border-left:1px solid var(--fp-line);border-right:1px solid var(--fp-line);border-bottom:1px solid var(--fp-line)}
.fp-stat b{display:block;font-size:17px;line-height:1.25;color:var(--fp-ink);font-weight:700}
.fp-stat span{display:block;font-size:11px;color:var(--fp-muted);margin-top:2px}
.fp-findings{margin:12px 0 0;border-left:3px solid var(--fp-warm);padding:8px 12px;background:#fbf3ed}
.fp-findings b{display:block;font-size:12px;color:var(--fp-warm);margin-bottom:4px}
.fp-findings a{display:block;font-size:13px;line-height:1.6;color:var(--fp-ink);text-decoration:none;padding:2px 0}
.fp-findings a:hover{text-decoration:underline;color:var(--fp-accent)}
.fp-hero-media .fp-photo{margin:0}.fp-hero-media img{max-height:330px;object-fit:contain;background:#f7f7f7}
.fp-hero-media .fp-note{margin-top:8px}
.fp-hero-thumbs{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}.fp-hero-thumbs button[aria-pressed="true"]{background:var(--fp-accent);color:#fff}.fp-hero-thumbs button[aria-pressed="false"]{background:#fff;color:var(--fp-accent)}@media(max-width:900px){.fp-hero-grid{grid-template-columns:1fr;gap:18px}.fp-hero-media{order:-1}.fp-hero-media img{max-height:260px}}.fp-navgroup{margin:0 0 10px;padding-bottom:6px;border-bottom:1px solid var(--fp-line)}.fp-navgroup b{display:block;font-size:10px;letter-spacing:.06em;color:var(--fp-accent);margin:6px 0 4px}.fp-navgroup a{padding-left:8px}.fp-sec-head{display:flex;justify-content:space-between;align-items:flex-start;gap:12px}.fp-share{border:1px solid var(--fp-line);background:#fff;color:var(--fp-muted);font-size:11px;padding:4px 8px;border-radius:3px;cursor:pointer;white-space:nowrap}.fp-share:hover{color:var(--fp-accent);border-color:var(--fp-accent)}@media(max-width:980px){.fp-layout{grid-template-columns:1fr}.fp-side{display:none}.fp-mobile-toc{display:block}.fp-main{padding:2px 20px 28px}.fp-hero,.fp-index-head{padding:24px 20px}.fp-index-grid{padding:20px;grid-template-columns:1fr}.fp-grid{grid-template-columns:1fr}.fp-focusbox{margin:0 20px}}
@media(max-width:520px){.fp h1{font-size:31px}.fp h2{font-size:21px}.fp-id{grid-template-columns:1fr}.fp-id div:nth-child(odd){border-right:0}.fp-timeline li{grid-template-columns:1fr;gap:2px}.fp-actions .fp-btn{flex:1 1 auto;justify-content:center}.fp-index-search{flex-direction:column}.fp-index-search button{width:100%}.fp-main{padding-left:14px;padding-right:14px}.fp-hero,.fp-index-head{padding-left:16px;padding-right:16px}}
@media print{.fp-side,.fp-mobile-toc,.fp-actions,.fp-toggle{display:none!important}.fp{border:0}.fp-layout{display:block}.fp-main{padding:0}.fp-section{break-inside:avoid}.fp{background:#fff}}

@media(max-width:640px){.card.mr-product-follow{padding:8px 10px!important;margin:6px 0!important;gap:6px!important;font-size:12px;line-height:1.4}.card.mr-product-follow>span:not(.mr-product-follow-note){display:none}.card.mr-product-follow .mr-product-follow-note{display:none}.card.mr-product-follow .mr-product-follow-btn{min-height:34px!important;padding:4px 10px!important;font-size:12px}.card.mr-product-follow a{min-height:34px!important;font-size:12px}}

.fp-back-top{position:fixed;right:18px;bottom:18px;z-index:60;display:none;min-height:40px;padding:6px 12px;border:1px solid var(--fp-accent);border-radius:4px;background:#fff;color:var(--fp-accent);font:600 12px/1 inherit;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.12)}.fp-back-top.show{display:block}.fp-back-top:hover{background:var(--fp-accent);color:#fff}

.fp-side a.active{color:var(--fp-accent)!important;font-weight:700;background:#eef4ff;border-radius:3px}

.fp-photo img{cursor:zoom-in}

@media print{.fp-side,.fp-mobile-toc,.fp-hero-thumbs,.fp-share,.fp-back-top,.fp-filter,.fp-actions,.mr-product-follow{display:none!important}.fp-layout{display:block!important}.fp-section[hidden]{display:block!important}.fp-hero-grid{display:block!important}.fp{background:#fff;border:0}.fp-hero--product{background:#fff}.fp-main{max-width:100%}.fp-spec-row[hidden]{display:table-row!important}.fp-src-item[hidden]{display:block!important}a{color:inherit;text-decoration:none}}

.fp-skip{position:absolute;left:-9999px;top:0;z-index:100;background:#fff;color:var(--fp-accent);padding:8px 12px;border:1px solid var(--fp-accent);border-radius:3px}.fp-skip:focus{left:12px}

@media print{#fp-progress{display:none!important}}

.fp-crumb{font-size:12px;color:var(--fp-muted);margin:0 0 6px}.fp-crumb a{color:var(--fp-accent);text-decoration:none}.fp-crumb a:hover{text-decoration:underline}

.fp-tag--basic{border-color:#8fbde6;color:var(--fp-accent);background:#f3f9ff}
.fp-card-sub{font-size:12px;color:var(--fp-muted);margin:0 0 8px;line-height:1.5}
.fp-card-summary{font-size:13px;line-height:1.65;color:var(--fp-ink);margin:0 0 10px}
.fp-card-facts{margin:0 0 10px;padding-left:18px;font-size:12px;line-height:1.7;color:var(--fp-ink)}
.fp-card-facts li{margin:0 0 3px}
/* ONE FACT ONE CLICK-001: unified evidence component + mobile parameter cards */
.fp-param-wrap{overflow-x:auto}
.fp-param-table{min-width:0;width:100%;table-layout:fixed}
.fp-param-table td,.fp-param-table th{overflow-wrap:anywhere;word-break:break-word}
.fp-evidence{display:flex;flex-direction:column;align-items:flex-start;gap:6px;min-width:0;max-width:100%}
.fp-ev-primary{display:inline-flex;align-items:center;gap:4px;min-height:44px;max-width:100%;padding:6px 10px;border:1px solid var(--fp-accent);border-radius:6px;background:#fff;color:var(--fp-accent);font-weight:700;font-size:12px;line-height:1.35;text-decoration:none;overflow-wrap:anywhere}
.fp-ev-primary:hover,.fp-ev-primary:focus-visible{background:#eef4ff;text-decoration:none;outline:2px solid var(--fp-accent);outline-offset:2px}
.fp-stat .fp-ev-primary{min-height:32px;margin-top:6px;padding:4px 8px;font-size:11px}
.fp-ev-more{font-size:12px;max-width:100%}
.fp-ev-more>summary{cursor:pointer;color:var(--fp-muted);min-height:44px;display:flex;align-items:center;padding:4px 0;line-height:1.5}
.fp-ev-body{margin-top:6px;padding:8px 10px;border-left:3px solid var(--fp-line);background:#f8fbff;font-size:12px;line-height:1.65;overflow-wrap:anywhere;max-width:100%}
.fp-ev-body p{margin:0 0 6px}.fp-ev-body ul{margin:4px 0 0;padding-left:18px}
.fp-ev-meta{font-size:11px;color:var(--fp-muted)}
.fp-ev-body blockquote{margin:4px 0 6px;padding:4px 8px;border-left:2px solid var(--fp-line);color:var(--fp-muted);font-size:11px}
@media(max-width:760px){
  .fp-param-wrap{overflow:visible;border:0;background:transparent}
  .fp-param-table{display:block;width:100%;min-width:0;border-collapse:separate}
  .fp-param-table thead{display:none}
  .fp-param-table tbody{display:flex;flex-direction:column;gap:10px}
  .fp-param-table tr{display:block!important;border:1px solid var(--fp-line);background:#fff;border-radius:8px;padding:10px 12px}
  .fp-param-table tr[hidden]{display:none!important}
  .fp-param-table td{display:block;border:0!important;padding:4px 0;width:auto;min-width:0}
  .fp-param-table td::before{content:attr(data-label);display:block;font-size:11px;font-weight:700;color:var(--fp-muted);letter-spacing:.02em;margin-bottom:2px}
  .fp-param-table td:nth-child(2){font-size:15px;font-weight:700}
  .fp-ev-primary{display:flex;width:100%;min-height:44px;justify-content:flex-start}
  .fp-ev-more>summary{min-height:44px;display:flex;align-items:center}
  .fp-mode button{min-height:44px;padding:8px 12px}
  .fp-mobile-toc{display:block;position:sticky;top:0;z-index:40;margin:0 0 10px}
  .fp-mobile-toc details{background:#fff}
  .fp-side{display:none}
  .fp-layout{display:block}
  .fp-table:not(.fp-param-table){min-width:0;width:100%}
}

.fp-cover-img{width:100%;height:100%;display:block;object-fit:contain;background:#071a32}
.fp-card-visual .fp-cover-img{object-fit:contain}
.fp-detail-cover{display:block;width:100%;height:auto;max-height:none;object-fit:contain;background:#071a32;border:0}
.fp-cover-figure{margin:0}
.fv-cover{margin:12px 0 16px;border:1px solid var(--fp-line);border-radius:8px;overflow:hidden;background:#071a32;max-width:760px}
.fv-visual{margin:-16px -16px 12px;height:122px;overflow:hidden}
.fv-visual .fp-cover-img{width:100%;height:100%;object-fit:contain;display:block}

.fp-official-card{width:100%;height:100%;display:block;object-fit:contain;background:#fff;padding:4px}
.fv-official{border:1px solid var(--fp-line);border-radius:10px;overflow:hidden;background:#fff;max-width:760px}
.fv-official .fp-official-cover{display:block;width:100%;height:auto;max-height:340px;object-fit:contain;background:#fff;padding:8px}
.fv-cover-caption{padding:8px 12px;margin:0;background:#fff;border-top:1px solid var(--fp-line)}
"""

def _visual_block(data=None) -> str:
    if not (isinstance(data, dict) and str(data.get("product_id", "")).endswith("01")):
        return """<div class="fp-visual" id="fp-visual"><div class="fp-card" style="border-style:dashed;background:#ffffff"><h3>官方产品图片待补充</h3><p>该产品仍处于初步研究/核验阶段；当前仓库与公开来源中尚未取得可核验的官方产品图片，因此不使用自绘示意图、AI 生成图片或虚假产品图片。取得官方图片并完成来源核验后直接引用原始图片。</p><p class="fp-small">本页只依据结构化研究数据与原始来源渲染；缺失字段明确标注。</p></div></div>"""
    return """<div class="fp-visual" id="fp-visual">
  <div class="fp-grid">
    <figure class="fp-photo">
      <img src="/flagship/assets/farawave-31mm-flower.jpg" alt="Boston Scientific FARAWAVE 31 mm 官方产品图：flower 形态" loading="lazy">
      <figcaption>官方产品图：FARAWAVE 31 mm，flower 形态。来源：Boston Scientific 官方产品页（原始 JPG 未修改）。</figcaption>
    </figure>
    <figure class="fp-photo">
      <img src="/flagship/assets/farawave-31mm-basket-angle.jpg" alt="Boston Scientific FARAWAVE 31 mm 官方产品图：basket/flower 形态与导丝" loading="lazy">
      <figcaption>官方产品图：FARAWAVE 31 mm，basket/flower 形态与导丝。来源：Boston Scientific 官方产品页（原始 JPG 未修改）。</figcaption>
    </figure>
  </div>
  <figure class="fp-photo" style="margin-top:12px"><img src="/flagship/assets/farawave-flower-callout-official.png" alt="Boston Scientific 官方 FARAPULSE flower 形态近景结构渲染图" loading="lazy" width="1068" height="600"><figcaption>官方产品页结构渲染图：FARAWAVE flower 形态与电极阵列（Boston Scientific 官方原图，未修改；用于观察结构，不是工程示意图）。</figcaption></figure>
  <p class="fp-note">以上为 Boston Scientific 官方产品页原图，直接引用、未修改；本页不使用自绘示意图或 AI 生成图片。原始出处：<a href="https://www.bostonscientific.com/us/en/healthcare-professionals/products/pulsed-field-ablation/farawave-pulsed-field-ablation-catheter/fp90000116.html" target="_blank" rel="noopener noreferrer">FARAWAVE Pulsed Field Ablation Catheter 官方产品页 ↗</a>。公开结构参数（31 mm、5 splines、20 电极）以 IFU/SSED 文本证据为准。</p>
</div>"""

def _section(sid, kicker, title, inner):
    return f'<section class="fp-section" id="{sid}"><div class="fp-sec-head"><div><div class="fp-kicker">{kicker}</div><h2>{title}</h2></div><button type="button" class="fp-share" data-share="{sid}" title="复制本节链接">复制本节链接</button></div>{inner}</section>'

def _id_links(data, ident):
    out=[]
    ref = ident.get("ref"); udi = ident.get("udi_di"); pma = ident.get("pma"); recall = ident.get("recall")
    if ref: out.append(f'<span class="fp-chip">REF <b>{_e(ref)}</b></span>')
    if udi: out.append(f'<a class="fp-chip" href="https://accessgudid.nlm.nih.gov/devices/{quote(str(udi))}" target="_blank" rel="noopener noreferrer">UDI-DI <b>{_e(udi)}</b> ↗</a>')
    if pma: out.append(f'<a class="fp-chip" href="https://api.fda.gov/device/pma.json?search=pma_number:{quote(str(pma))}&amp;limit=5" target="_blank" rel="noopener noreferrer">PMA <b>{_e(pma)}</b> ↗</a>')
    if ident.get("product_code"): out.append(f'<span class="fp-chip">产品码 <b>{_e(ident.get("product_code"))}</b></span>')
    if recall: out.append(f'<span class="fp-chip fp-chip--accent">召回 <b>{_e(str(recall).split(" (")[0])}</b></span>')
    if ident.get("clinical_trial"): out.append(f'<span class="fp-chip">临床 <b>{_e(str(ident.get("clinical_trial")).split(",")[0])}</b></span>')
    return "".join(out)

def _ids_table(data, ident):
    left = [
        ("制造商", _company_label(ident.get("manufacturer")) or "—"),
        ("监管申请人", str(ident.get("regulatory_applicant") or ident.get("manufacturer") or "—").replace("Farapulse, Inc. (Boston Scientific)","Farapulse, Inc.（波士顿科学）")),
        ("产品家族", "FARAWAVE 1.0 脉冲电场消融导管" if str(ident.get("product_family") or "").startswith("FARAWAVE 1.0 Pulsed Field") else (ident.get("product_family") or data.get("title_zh") or "—")),
        ("目标型号", ident.get("specific_model") or "—"),
        ("REF", ident.get("ref") or "—"),
        ("UDI-DI", ident.get("udi_di") or "—"),
        ("PMA", ident.get("pma") or "—"),
        ("产品码", ident.get("product_code") or "—"),
    ]
    right = [
        ("召回", ident.get("recall") or "—"),
        ("临床试验", ident.get("clinical_trial") or "—"),
        ("技术领域", "脉冲电场消融（PFA）" if data.get("product_id", "").endswith("01") else "—"),
        ("证据截止", str(data.get("generated_at") or "—")[:10]),
        ("核验状态", "部分核验：监管/临床/召回可行；部分原文与工程细节未公开"),
        ("原始来源", f"{len(data.get('sources') or [])} 条来源记录"),
        ("适用地区", "美国 FDA（PMA）；其他地区待核验"),
        ("ID 说明", "点击参数或来源编号可查看证据；未知项明确标出"),
    ]
    rows=""
    for i in range(8):
        l=left[i]; r=right[i]
        rows += f'<div><dt>{_e(l[0])}</dt><dd>{_e(l[1])}</dd></div><div><dt>{_e(r[0])}</dt><dd>{_e(r[1])}</dd></div>'
    return '<dl class="fp-id">' + rows + '</dl>'

def _spec_cn(s):
    p=str(s.get("parameter") or ""); v=str(s.get("value") or "—"); u=str(s.get("unit") or "")
    ex=""
    en={"型号/REF":"Model / REF","UDI-DI":"UDI-DI","导管轴外径":"Catheter shaft outer diameter","完全展开远端直径":"Fully deployed distal diameter","可用长度":"Usable length","电极数":"Electrode count","导丝兼容":"Guidewire compatibility","鞘管兼容":"Sheath compatibility","部署形态":"Deployment configuration","灭菌与使用":"Sterilization and use"}.get(p,"")
    for k,val in {"型号":"Model / REF","导管轴外径":"Catheter shaft outer diameter","完全展开远端直径":"Fully deployed distal diameter","可用长度":"Usable length","电极数":"Electrode count","导丝兼容":"Guidewire compatibility","鞘管兼容":"Sheath compatibility","部署形态":"Deployment configuration","灭菌与使用":"Sterilization and use","材料":"Materials"}.items():
        if k in p: en=val
    if "电极数" in p: v="20 个电极（每瓣 4 个，共 5 瓣）"; u="个"; ex="5 条 spline 各 4 个电极，构成篮状/花瓣式消融阵列。"
    elif "导管轴外径" in p: v="12F（约 4.0 mm）"; u=""; ex="导管轴外径决定血管入路与鞘管兼容性；约 4.0 mm 为换算值。"
    elif "可用长度" in p: v="115 cm"; u=""; ex="有效工作长度，影响经股静脉入路可到达的心腔位置。"
    elif "完全展开远端直径" in p: v="31 mm（本目标型号）；同家族另有 35 mm"; u=""; ex="指远端完全展开后的直径，不是导管轴直径。"
    elif "导丝兼容" in p: v="兼容导丝直径 0.035 英寸；最小长度 180 厘米"; u=""; ex="over-the-wire 操作需同时满足导丝直径与最小长度要求。"
    elif "鞘管兼容" in p: v="FARADRIVE 可调弯鞘（有效长度 74 cm，REF M004PF21M402）"; u=""; ex="配套可调弯鞘，用于支撑与定向。"
    elif "灭菌" in p or "使用" in p: v=v.replace("STERILE, EO（环氧乙烷）；single use","环氧乙烷灭菌（EO）；一次性使用"); u=""
    if u in ("French","electrodes","inch / cm","cm"): u=""
    return p, v, u, ex, en

def _spec_category(parameter):
    p=str(parameter or "")
    if any(k in p for k in ("灭菌","包装","一次性","储存","运输","温度","shelf")): return "包装、灭菌与储运"
    if any(k in p for k in ("电极",)): return "电极系统"
    if any(k in p for k in ("导丝","鞘管","导管轴外径","可用长度","工作长度")): return "导管、导丝与鞘管"
    if any(k in p for k in ("配套","发生器","连接线","电缆","发生器")): return "配套设备"
    if any(k in p for k in ("材料","生物相容","合金","绝缘")): return "材料与生物相容性"
    if any(k in p for k in ("电气","电压","电流","阻抗","漏电","安全")): return "电气安全"
    if any(k in p for k in ("验证","测试","试验","bench")): return "工程验证"
    if any(k in p for k in ("未公开","未知","未披露")): return "未公开技术参数"
    if any(k in p for k in ("直径","形态","外形","结构")): return "外形与结构"
    return "基础物理规格"

_FARAWAVE_PAGE_MAP = {
    "S04": [(2,"SSED 第2页：适应证（PAF 肺静脉隔离）"),(5,"SSED 第5页：FARAWAVE 导管台架测试 Table 1"),(6,"SSED 第6页：连接电缆/发生器与 12 项猪研究（49 只）"),(9,"SSED 第9页：环氧乙烷灭菌 SAL 10^-6"),(37,"SSED 第37页：ADVENT 结论")],
    "S26": [(2,"SSED 第2页：适应证"),(5,"SSED 第5页：台架测试 Table 1"),(6,"SSED 第6页：连接电缆/发生器与猪研究"),(9,"SSED 第9页：EO 灭菌"),(37,"SSED 第37页：ADVENT 结论")],
    "S05": [(2,"IFU 第2页：12F 导管、31/35 mm、预期用途/PAF"),(3,"IFU 第3页：禁忌症与警告"),(7,"IFU 第7页：>75 岁患者数据有限注意事项"),(9,"IFU 第9页：ADVENT 临床研究"),(38,"IFU 第38页：FARASTAR PFA 发生器")],
    "S28": [(2,"IFU 第2页：12F 导管、31/35 mm、预期用途/PAF"),(3,"IFU 第3页：禁忌症与警告"),(7,"IFU 第7页：>75 岁患者数据有限注意事项"),(9,"IFU 第9页：ADVENT 临床研究"),(38,"IFU 第38页：FARASTAR PFA 发生器")],
    "S15": [(1,"S007 批准函第1页：2025-07-03 持续性 AF 标签扩展")],
    "S16": [(6,"S007 SSED 第6页：ADVANTAGE AF Phase 1（355 入组/260 治疗）"),(15,"S007 SSED 第15页：年龄均值 66.2±9.3、中位 67.5、范围 35.0–87.0")],
    "S17": [(2,"S007 IFU 第2页：持续性 AF（<1 年）肺静脉+后壁适应证"),(37,"S007 IFU 第37页：LAPW 隔离部署章节")],
    "S27": [(1,"P230030 批准函第1页：2024-01-30，PMA P230030")],
}
def _source_url_by_id(data, sid):
    for s in (data or {}).get("sources") or []:
        if isinstance(s, dict) and str(s.get("id")) == str(sid):
            u = str(s.get("url") or "")
            return u if u.startswith(("http://", "https://")) else ""
    return ""
def _page_url(data, sid, page):
    u = _source_url_by_id(data, sid)
    if not u: return ""
    return u + "#page=" + str(page)
def _page_jumps(source_text, data):
    ids = re.findall(r"S\d{2}", str(source_text or ""))
    out = []
    seen = set()
    for sid in ids:
        for pg, topic in _FARAWAVE_PAGE_MAP.get(sid, []):
            key = (sid, pg)
            if key in seen: continue
            seen.add(key)
            u = _page_url(data, sid, pg)
            if u:
                _t = ""
                for _s in (data or {}).get("sources") or []:
                    if isinstance(_s, dict) and str(_s.get("id")) == str(sid):
                        _t = str(_s.get("title") or "")
                        break
                _t = _clean(_t)
                _label = (_t[:28] + ("…" if len(_t) > 28 else "")) if _t else "原始来源"
                out.append('<a class="fp-src-ref" href="' + _e(u) + '" target="_blank" rel="noopener noreferrer" title="' + _e(topic) + '">' + _e(_label) + ' 第' + str(pg) + '页 ↗</a>')
    return " · ".join(out)
def _page_locators(data):
    rows = []
    for sid, pages in _FARAWAVE_PAGE_MAP.items():
        title = ""
        for s in data.get("sources") or []:
            if isinstance(s, dict) and str(s.get("id")) == sid:
                title = str(s.get("title") or sid); break
        for pg, topic in pages:
            u = _page_url(data, sid, pg)
            if not u: continue
            _lab = (_clean(title)[:30] + ("…" if len(_clean(title)) > 30 else "")) if _clean(title) else "原始来源"
            rows.append("<tr><td><a class='fp-src-ref' href='#src-" + _e(sid) + "' title='查看原始来源：" + _e(title) + "'>" + _e(_lab) + "</a></td><td>" + _e(title) + "</td><td>" + _e(topic) + "</td><td>PDF 物理第 <b>" + str(pg) + "</b> 页</td><td><a class='fp-orig' href='" + _e(u) + "' target='_blank' rel='noopener noreferrer'>打开第 " + str(pg) + " 页 ↗</a></td></tr>")
    if not rows:
        return '<p class="fp-muted">尚未登记页级证据定位。</p>'
    table = '<div class="fp-table-wrap"><table class="fp-table"><thead><tr><th>来源</th><th>原始文件</th><th>对应技术事实</th><th>位置</th><th>精准定位</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>"
    return table + '<p class="fp-note">页码为 PDF 物理页码（按技术档案登记的关键页核实；与文件印刷页码可能不同）。FDA PDF 浏览器/微信预览可能不自动跳页，请按“第 X 页 + 章节/表格”核对；#page=N 为 PDF 标准打开参数，是否自动定位取决于阅读器。</p><p class="fp-small">查看参数表或证据中心时，来源编号旁的 pN ↗ 也可直接打开对应 PDF 物理页。</p>'

_BRAND_SHORT = (("philips", "飞利浦"), ("飞利浦", "飞利浦"), ("boston scientific", "波士顿科学"),
                ("medtronic", "美敦力"), ("abbott", "雅培"), ("edwards", "爱德华"), ("ge healthcare", "GE 医疗"),
                ("dräger", "德尔格"), ("drager", "德尔格"), ("ethicon", "爱惜康"), ("masimo", "Masimo"))


def _short_text(value, limit: int = 26) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= limit else text[:max(1, limit - 1)].rstrip() + "…"


def _brand_short(data) -> str:
    blob = ""
    if isinstance(data, dict):
        blob = " ".join(str(data.get(k) or "") for k in ("title_zh", "title_en"))
        ident = data.get("identity") or {}
        if isinstance(ident, dict):
            blob += " " + str(ident.get("manufacturer") or "")
    low = blob.lower()
    for key, value in _BRAND_SHORT:
        if key in low:
            return value
    return "厂商"


def _source_map(data) -> dict[str, dict]:
    out: dict[str, dict] = {}
    if isinstance(data, dict):
        for s in data.get("sources") or []:
            if isinstance(s, dict) and s.get("id"):
                out[str(s.get("id"))] = s
    return out


def _param_source_ids(item: dict) -> list[str]:
    ids: list[str] = []
    for key in ("primary_source_id", "source_ids", "sources", "source"):
        val = item.get(key)
        if isinstance(val, (list, tuple)):
            vals = val
        else:
            vals = [val]
        for v in vals:
            if v is None:
                continue
            for part in re.findall(r"[A-Za-z]\d{2,3}", str(v)):
                if part not in ids:
                    ids.append(part)
    return ids


def _is_pdf_url(url: str) -> bool:
    return str(url or "").lower().split("?")[0].split("#")[0].endswith(".pdf")


def _grade_label(grade) -> str:
    s = str(grade or "").strip()
    if not s:
        return "未标注"
    head = s[0].upper()
    if head == "A":
        return "A 级（监管原件 / 官方注册）"
    if head == "B":
        return "B 级（同行评审 / 二次研究）"
    if head == "C":
        return "C 级（厂商公开资料）"
    return "未标注"


def _status_label(status) -> str:
    s = str(status or "").strip()
    low = s.lower()
    if not s:
        return "—"
    if "vendor" in low:
        return "厂商声明（待独立核实）"
    if "unknown" in low or "未知" in s:
        return "未公开（待核实）"
    if "fact" in low:
        return "已披露事实"
    return s


def _evidence_target(item: dict, data) -> dict[str, Any]:
    """Resolve one human-readable primary source link. Claim fields win; else shared sources map."""
    url = str(item.get("primary_source_url") or "").strip()
    source_type = str(item.get("source_type") or "").strip()
    page = item.get("page_number")
    table = item.get("table_number")
    figure = item.get("figure_number")
    section = str(item.get("section") or "").strip()
    source_title = str(item.get("source_title_zh") or item.get("document_title") or item.get("source_title") or "").strip()
    company = _brand_short(data)
    if not url.startswith(("http://", "https://")):
        smap = _source_map(data)
        primary_id = str(item.get("primary_source_id") or "").strip()
        ids = ([primary_id] if primary_id else []) + _param_source_ids(item)
        url = ""
        for sid in ids:
            s = smap.get(sid)
            if s and str(s.get("url") or "").startswith(("http://", "https://")):
                url = str(s.get("url"))
                source_title = str(s.get("title") or s.get("publisher") or source_title)
                source_type = str(s.get("type") or source_type)
                break
    if not url.startswith(("http://", "https://")):
        return {}
    if source_type == "official_product_page":
        base = f"{company}官方规格" if company != "厂商" else "官方产品规格"
    elif source_type in ("ifu", "premarket_technical_file", "fda_pma", "fda_510k", "fda_recall", "recall"):
        base = "FDA 原始文件"
    elif source_type in ("pubmed", "paper", "publication"):
        base = "论文原文"
    elif source_type == "patent":
        base = "专利原文"
    elif source_type == "clinical_trial":
        base = "临床试验记录"
    elif source_type in ("udi_registry", "official_udi_page"):
        base = "FDA 注册记录"
    else:
        hay = (source_title + " " + url).lower()
        matched_brand = next((cn for key, cn in _BRAND_SHORT if key in hay), "")
        if matched_brand:
            base = f"{matched_brand}官方资料"
        else:
            base = _short_text(source_title or _TYPE_CN.get(source_type) or "原始来源", 24)
    locator = ""
    page_num = None
    if page not in (None, ""):
        try:
            page_num = int(page)
            locator = f" · 第{page_num}页"
        except (TypeError, ValueError):
            page_num = None
    if not locator and table not in (None, ""):
        locator = f" · Table {table}"
    if not locator and figure not in (None, ""):
        locator = f" · 图{figure}"
    if not locator and section and source_type not in ("official_product_page", "udi_registry", "official_udi_page"):
        locator = " · " + _short_text(section.replace("—", "-"), 18)
    href = url
    if page_num is not None and _is_pdf_url(url) and "#page=" not in href:
        href = href.split("#")[0] + f"#page={page_num}"
    return {"url": href, "label": f"查看{base}{locator} ↗", "title": source_title, "section": section,
            "page": page_num, "source_type": source_type}


def _public_telemetry_html(html: str) -> str:
    """Turn public collector-status logs (HTTP 200 / Fetched ...) into readable Chinese."""
    import re as _re
    s = _re.sub(r"（HTTP\s*200）", "（可正常访问）", html)
    s = _re.sub(r"\bFetched\s+(20\d\d-\d\d-\d\d)\s+HTTP\s*200\s*;?", r"核实于 \1，可正常访问；", s, flags=_re.I)
    s = _re.sub(r"(20\d\d-\d\d-\d\d)\s+link probe:\s*HTTP\s*200\.?", r"\1 链接核实可正常访问。", s, flags=_re.I)
    s = _re.sub(r"\d{4}-\d{2}-\d{2}\s+official page fetch\s+HTTP\s*200;?", "官方页面核实可正常访问；", s, flags=_re.I)
    s = _re.sub(r"fetch\s+HTTP\s*200", "可正常访问", s, flags=_re.I)
    s = _re.sub(r"\bfetched\s+(20\d\d-\d\d-\d\d)\b", r"核实于 \1", s, flags=_re.I)
    s = _re.sub(r"HTTP\s*200", "可正常访问", s, flags=_re.I)
    return s


def _public_condition_text(value) -> str:
    """Public condition text: remove collector logs and translate common English source labels."""
    import re as _re
    s = " ".join(str(value or "").split())
    if not s:
        return ""
    s = _re.sub(r"[;；,，]?\s*(?:fetched|retrieved|checked|crawled)\b[^;；]*?(?:HTTP\s*\d{3})?(?:\s*\d{4}-\d{2}-\d{2})?[;；]?$", "", s, flags=_re.I).strip(" ;；,，")
    pairs = (
        ("UDI description + official product page", "UDI 登记描述与官方产品页"),
        ("UDI description", "UDI 登记描述"),
        ("UDI record", "UDI 登记记录"),
        ("Official product page", "官方产品页"),
        ("official product page", "官方产品页"),
        ("Specifications section", "规格区"),
        ("specifications section", "规格区"),
        ("manufacturer official page", "厂商官方页"),
        ("FDA official record", "FDA 官方记录"),
    )
    for a, b in pairs:
        s = s.replace(a, b)
    s = s.replace(". ", "；").replace("; ", "；").replace(" ,", "，")
    s = _re.sub(r"(?:；|;|,)?\s*(?:fetched|HTTP)\s*\d*[;；]?$", "", s, flags=_re.I)
    s = _re.sub(r"\s+", " ", s).strip(" ;；,，")
    return s


def _primary_evidence_link(item: dict, data, param_name: str = "") -> str:
    target = _evidence_target(item, data)
    if not target:
        return ""
    ctx = " · ".join(x for x in (param_name, target.get("title"), target.get("section")) if x)
    return (f'<a class="fp-ev-primary" href="{_e(target["url"])}" target="_blank" rel="noopener noreferrer"'
            f' aria-label="{_e("打开原始证据：" + (ctx or target["label"]))}" title="{_e(ctx or "打开原始证据")}">'
            f'{_e(target["label"])}</a>')


def _evidence_details(item: dict, data, param_name: str = "", *, extra_html: str = "") -> str:
    maps = _source_map(data)
    primary_id = str(item.get("primary_source_id") or "").strip()
    links: list[str] = []
    seen: set[str] = set()
    for sec in item.get("secondary_sources") or []:
        if not isinstance(sec, dict):
            continue
        u = str(sec.get("url") or "").strip()
        if not u.startswith(("http://", "https://")) or u in seen:
            continue
        seen.add(u)
        sid = str(sec.get("source_id") or "").strip()
        desc = " · ".join(x for x in (_short_text(sec.get("section"), 32), _short_text(sec.get("excerpt") or sec.get("note"), 90)) if x)
        links.append(f'<li><a href="{_e(u)}" target="_blank" rel="noopener noreferrer">查看辅助来源{("（" + _e(sid) + "）") if sid else ""} ↗</a>'
                     + (f'<span class="fp-ev-meta"> — {_e(desc)}</span>' if desc else "") + '</li>')
    ids = _param_source_ids(item)
    for sid in ids:
        if sid == primary_id:
            continue
        s = maps.get(sid) or {}
        u = str(s.get("url") or "").strip()
        if u.startswith(("http://", "https://")):
            if u in seen:
                continue
            seen.add(u)
            links.append(f'<li><a href="{_e(u)}" target="_blank" rel="noopener noreferrer">查看辅助来源（{_e(sid)}）↗</a>'
                         f'<span class="fp-ev-meta"> — {_e(_short_text(s.get("title") or "", 46))}</span></li>')
        else:
            links.append(f'<li>来源编号 {_e(sid)}（内部登记，不提供外链）</li>')
    meta = []
    grade = item.get("evidence_grade") or item.get("grade")
    if grade:
        meta.append("证据等级：" + _grade_label(grade))
    if item.get("status"):
        meta.append("状态：" + _status_label(item.get("status")))
    if item.get("verification_status"):
        meta.append("核实：" + ("已核实" if str(item.get("verification_status")).lower() == "verified" else _short_text(item.get("verification_status"), 20)))
    _date_value = item.get("verified_at") or (data.get("generated_at") if isinstance(data, dict) else "")
    if _date_value:
        meta.append("核实日期：" + str(_date_value)[:10])
    body: list[str] = []
    if meta:
        body.append('<p class="fp-ev-meta">' + " · ".join(_e(x) for x in meta) + "</p>")
    model = item.get("applicable_model") or item.get("applies_to")
    cond = _public_condition_text(item.get("applicable_conditions") or item.get("condition") or "")
    if model:
        body.append(f"<p><b>适用型号</b>：{_e(model)}</p>")
    if cond:
        body.append(f"<p><b>适用条件</b>：{_e(cond)}</p>")
    explanation = item.get("chinese_explanation")
    if explanation:
        body.append(f"<p><b>中文说明</b>：{_e(explanation)}</p>")
    excerpt = item.get("original_excerpt") or item.get("original_value")
    if excerpt:
        body.append(f"<blockquote><b>原文摘录</b>：{_e(_short_text(excerpt, 260))}</blockquote>")
    if item.get("uncertainty"):
        body.append(f"<p><b>不确定性</b>：{_e(item.get('uncertainty'))}</p>")
    if item.get("engineering_relevance"):
        body.append(f"<p><b>研发相关性</b>：{_e(item.get('engineering_relevance'))}</p>")
    if links:
        body.append("<p><b>更多依据</b></p><ul>" + "".join(links) + "</ul>")
    if extra_html:
        body.append(extra_html)
    if not body:
        return ""
    _grade_src = str(item.get("evidence_grade") or item.get("grade") or "").strip()
    _grade_short = _grade_src[:1].upper() if _grade_src else "—"
    return ('<details class="fp-ev-more"><summary>更多依据与说明 · 查看证据 · 等级 '
            + _e(_grade_short) + '</summary><div class="fp-ev-body">'
            + "".join(body) + "</div></details>")

def _evidence_cell(item: dict, data, param_name: str = "", *, extra_html: str = "") -> str:
    primary = _primary_evidence_link(item, data, param_name)
    details = _evidence_details(item, data, param_name, extra_html=extra_html)
    if not primary and not details:
        return '<span class="fp-ev-meta">暂无公开来源</span>'
    return '<div class="fp-evidence">' + primary + details + '</div>'


def _param_table_html(headers, rows, row_attrs=None) -> str:
    head = "".join(f"<th>{_e(h)}</th>" for h in headers)
    attrs = row_attrs or [""] * len(rows)
    body = []
    for cells, attr in zip(rows, attrs):
        tds = "".join(f'<td data-label="{_e(h)}">{cell}</td>' for h, cell in zip(headers, cells))
        body.append(f"<tr{attr}>{tds}</tr>")
    return ('<div class="fp-table-wrap fp-param-wrap"><table class="fp-table fp-param-table"><thead><tr>'
            + head + "</tr></thead><tbody>" + "".join(body) + "</tbody></table></div>")


def _spec_matching(data, needle: str) -> dict:
    specs = data.get("specifications") if isinstance(data, dict) else None
    if isinstance(specs, list):
        for s in specs:
            if isinstance(s, dict) and needle in str(s.get("parameter") or ""):
                return s
    if isinstance(specs, dict):
        for k, v in specs.items():
            if needle in str(k) or needle in str(v):
                return {"parameter": str(k), "value": str(v)}
    return {}


def _fara_ev(data, needle: str, param_name: str = "") -> str:
    spec = _spec_matching(data, needle)
    if not spec and needle == "型号/REF":
        spec = {"source": "S05", "source_type": "ifu"}
    return _primary_evidence_link(spec, data, param_name or needle) if spec else ""


def _specs_table(data):
    specs = data.get("specifications") or []
    if not specs: return '<p class="fp-muted">公开参数尚未整理，详见证据中心。</p>'
    cats=[]
    for s in specs:
        if isinstance(s,dict):
            c=_spec_category(str(s.get("parameter") or ""))
            if c not in cats: cats.append(c)
    _cc={c:sum(1 for s in specs if isinstance(s,dict) and _spec_category(str(s.get("parameter") or ""))==c) for c in cats}
    bar='<div class="fp-filter" role="group" aria-label="参数分类"><button type="button" data-speccat="all" aria-pressed="true">全部（'+str(len(specs))+'）</button>'+''.join(f'<button type="button" data-speccat="{_e(c)}" aria-pressed="false">{_e(c)}（{_cc[c]}）</button>' for c in cats)+'<input type="search" id="fp-spec-search" placeholder="搜索参数：电极、导丝、长度…" aria-label="搜索参数"><button type="button" class="fp-orig" id="fp-spec-clear">清空参数搜索</button><button type="button" class="fp-orig" id="fp-copy-specs">复制参数表</button><span class="fp-filter-count" id="fp-spec-count" aria-live="polite"></span></div>'
    headers=["参数","公开值","适用型号 / 条件","原始依据"]
    rows=[]; attrs=[]
    for s in specs:
        if not isinstance(s, dict): continue
        pn, vv, uu, ex, en = _spec_cn(s)
        val = _e(vv); unit = (" " + _e(uu)) if uu else ""
        exline = (f'<br><span class="fp-small">{_e(ex)}</span>') if ex else ''
        cat = _spec_category(pn)
        enline = (f'<br><span class="fp-small">English: {_e(en)}</span>') if en else ''
        model = s.get("applicable_model") or s.get("applies_to") or "—"
        cond = _public_condition_text(s.get("applicable_conditions") or s.get("condition") or "")
        jumps = _page_jumps(s.get("source") or "", data)
        extra = (f'<p><b>PDF 页级定位</b>：{jumps}</p>' if jumps else '')
        ev_cell = _evidence_cell(s, data, pn, extra_html=extra)
        rows.append([
            f'<span class="fp-small">{_e(cat)}</span><br><b>{_e(pn)}</b>{enline}',
            val + unit + exline,
            _e(model) + (f'<br><span class="fp-small">{_e(cond)}</span>' if cond else ""),
            ev_cell,
        ])
        attrs.append(f' class="fp-spec-row" data-speccat="{_e(cat)}"')
    return "".join([bar, _param_table_html(headers, rows, attrs),
                    '<div id="fp-spec-empty" class="fp-muted" style="display:none;padding:12px 0">未找到匹配的参数，请调整关键词或切换参数分类。</div>',
                    '<p class="fp-note">每行主链接一键直达原始来源（页码/表号/图号来自已核实数据）；其余来源、证据等级、原文摘录与登记编号在「更多依据与说明」。未获得原文的字段不以推测补齐。</p>'])


def _components(data):
    rows = data.get("system_components") or []
    out=[]
    for c in rows:
        if not isinstance(c, dict): continue
        name=str(c.get("component") or "")
        role=str(c.get("role") or "—")
        if "FARAWAVE PFA Catheter" in name:
            name="FARAWAVE 脉冲电场消融导管（31 mm，M004PF41M401）"; role="目标产品；over-the-wire 导丝操作；5 条 spline、20 个电极"
        elif "FARASTAR PFA Generator" in name:
            name="FARASTAR 脉冲电场消融发生器"; role="能量输出发生器；需要配合使用的兼容设备"
        elif "Connection Cable" in name:
            name="FARASTAR 导管连接电缆"; role="连接导管与发生器"
        elif "FARADRIVE Steerable Sheath" in name:
            name="FARADRIVE 可调弯鞘（74 cm，REF M004PF21M402）"; role="可调弯鞘；兼容性按厂商/产品页"
        elif "Recording System" in name:
            name="FARASTAR 记录系统模块 / 刺激电缆（系统家族）"; role="记录/刺激集成；为系统级，不属于本导管消融机制的核心"
        elif "FARAWAVE NAV" in name:
            name="FARAWAVE NAV 脉冲电场消融导管"; role="后续/平行系统家族成员，带标测/导航（NAV）；不等同于本型号"
        out.append(f'<div class="fp-card"><h3>{_e(name)}</h3><p>{_e(role)}</p><p class="fp-small">来源 {_src_links(c.get("source") or "—", data)} · 等级 {_e(c.get("grade") or "—")}</p></div>')
    gallery = """<div class="fp-grid" style="margin-top:12px">
  <figure class="fp-photo"><img src="/flagship/assets/farastar-generator-official.png" alt="FARASTAR 发生器官方产品图" loading="lazy" width="1302" height="1302"><figcaption>FARASTAR 发生器官方产品图（Boston Scientific 官方产品页原图，未修改）。</figcaption></figure>
  <figure class="fp-photo"><img src="/flagship/assets/faradrive-sheath-official.jpg" alt="FARADRIVE 可调弯鞘官方产品图" loading="lazy" width="1302" height="1302"><figcaption>FARADRIVE 可调弯鞘官方产品图（Boston Scientific 官方产品页原图，未修改）。</figcaption></figure>
</div><p class="fp-note">以上为官方产品页真实图片，直接引用、未修改；不使用自绘或生成图片。</p>"""
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">尚未整理。</p>') + '</div>' + gallery

def _principle(data):
    p=data.get("technology_principle") or {}
    work=data.get("workflow") or []
    steps="".join(f'<li>{_e(x if isinstance(x,str) else _clean(x))}</li>' for x in work)
    disclosed=p.get("product_specific_disclosed") or []
    d_zh=["over-the-wire 导管；可部分展开为篮状（basket）、完全展开为花瓣状（flower）","5 条 spline，每条 4 个电极","31/35 mm 完全展开直径","必须配合 FARASTAR 发生器与连接电缆","适应证来自 PMA 与 ADVENT 试验"]
    not_zh=["脉冲波形电压、脉宽、脉冲间隔、总脉冲数与能量设置","电极极性/时序与发生器控制算法","损伤深度/耐久性台架阈值与专有波形"]
    dl="".join(f'<li>{_e(x)}</li>' for x in d_zh)
    nl="".join(f'<li>{_e(x)}</li>' for x in not_zh)
    return f"""<div class="fp-grid">
<div class="fp-card"><h3>医学工程通用原理</h3><p>脉冲电场消融（Pulsed Field Ablation，PFA）利用高压脉冲电场在目标心肌组织产生不可逆电穿孔（Irreversible Electroporation，IRE）；openFDA QZI 通用名称明确包含“with Irreversible Electroporation”（S14）。FARAWAVE 的 5 条 spline 篮状/花瓣结构将 20 个电极贴靠肺静脉前庭组织以释放能量（S05/S04）。</p></div>
<div class="fp-card"><h3>本产品公开实现</h3><ul class="fp-unknowns">{dl}</ul></div>
<div class="fp-card"><h3>未公开 / 不写成事实</h3><ul class="fp-unknowns">{nl}</ul></div>
<div class="fp-card"><h3>工作流程（公开描述）</h3><ol>{steps or '<li>尚未整理</li>'}</ol></div>
</div><p class="fp-note">通用原理用于理解技术路线，不代表本产品专有参数；涉及电场、波形或材料的具体实现，仅以公开原始文件为准。</p><details class="fp-fact"><summary>查看原始英文记录</summary><div class="fp-fact-body"><p><b>Generic principle (EN)</b>: {_e(p.get('generic_principle') or '—')}</p><p><b>Disclosed (EN)</b>: {_e('; '.join(str(x) for x in disclosed))}</p><p><b>Not disclosed (EN)</b>: {_e('; '.join(str(x) for x in (p.get('not_disclosed') or [])))}</p></div></details>"""

def _timeline(data):
    ev=[]
    reg=data.get("regulatory") or {}
    if reg.get("original_approval"): ev.append((reg.get("original_approval"), "FDA PMA 原始批准", reg.get("original_decision") or "", "S04/S06"))
    sup_cn={"S002":"批准后研究方案协议（PAS）","S003":"设计与组件更新：FARAWAVE 导管、FARASTAR 标测/记录模块与发生器","S007":"标签与适应证扩展：症状性持续性 AF（发作<1年）支持，依据 ADVANTAGE AF Phase 1（NCT05443594）","S012":"标签变更（当前最新标签补充）","S026":"MedRadar 记录 P230030/S026 事件；待核对原始文件","S027":"MedRadar 记录 P230030/S027（FARASTAR 导管连接电缆）；待核对原始文件"}
    for s in reg.get("key_supplements") or []:
        if isinstance(s, dict) and s.get("date"):
            code=str(s.get("s") or "补充"); desc=sup_cn.get(code, s.get("summary") or s.get("reason") or "")
            ev.append((s.get("date"), f"PMA P230030/{code}", desc, "S06"))
    for r in data.get("recalls") or []:
        if isinstance(r, dict):
            if r.get("event_date_initiated"):
                reason_cn="部分批次导管远端电极环潜在裂纹" if r.get("number")=="Z-2278-2025" else (r.get("reason") or "")[:160]
                ev.append((r.get("event_date_initiated"), f"召回 {r.get('number') or ''} 发起", reason_cn, _clean(r.get("sources") or "")))
            if r.get("event_date_posted"): ev.append((r.get("event_date_posted"), f"召回 {r.get('number') or ''} 公示", "FDA 召回公告发布", _clean(r.get("sources") or "")))
    for t in data.get("clinical_trials") or []:
        if isinstance(t, dict):
            acr=str(t.get("acronym") or ""); ttitle="ADVENT 关键性随机对照研究（FARAPULSE 系统 vs 热消融）" if "ADVENT" in acr.upper() else ("ADVANTAGE AF Phase 1 单臂研究（持续性 AF 标签扩展支持）" if "ADVANTAGE" in acr.upper() else (t.get("title") or ""))
            if t.get("start"): ev.append((t.get("start"), f"{acr or t.get('nct') or '临床试验'} 开始", ttitle, _clean(t.get("sources") or "")))
            if t.get("primary_completion"): ev.append((t.get("primary_completion"), f"{t.get('acronym') or t.get('nct') or '临床试验'} 主要完成", "研究状态：" + str(t.get("status") or "—"), _clean(t.get("sources") or "")))
    for g in data.get("generation_evolution") or []:
        if isinstance(g, dict) and g.get("label"):
            _lab=str(g.get("label") or ""); _rel=str(g.get("relation") or "")
            if "FARAWAVE 1.0" in _lab:
                _lab="FARAWAVE 1.0（31/35 mm）"; _rel="当前目标产品代际（31/35 mm）"
            elif "FARAWAVE NAV" in _lab:
                _lab="FARAWAVE NAV 脉冲电场消融导管"; _rel="PMA 补充 S003/S007 中列为额外系统组件；不等同于目标型号，确切代际/差异待核验"
            elif "FARAPULSE" in _lab or "FARAPOINT" in _lab:
                _rel="后续补充中的系统家族名称；无原始文件支持时不称为目标导管的直接前代/后代"
            ev.append(("产品代际", _lab, _rel, _clean(g.get("evidence") or g.get("source") or "")))
    def key(x):
        return str(x[0] or "9999")
    ev.sort(key=key)
    out=[]
    for date,title,desc,src in ev:
        out.append(f'<li><time>{_e(date)}</time><div><b>{_e(title)}</b><p>{_e(desc)} <span class="fp-small">来源 {_src_links(src, data)}</span></p></div></li>')
    date_note = '<p class="fp-note">时间轴按公开记录的发生/批准/发布日期排列；MedRadar 收录日期与原始发生日期分开标注。公告日期、批准日期与召回发起日期不混用。</p>'
    return '<ul class="fp-timeline">' + ("".join(out) or '<li><time>—</time><div>暂无结构化时间轴记录</div></li>') + '</ul>' + date_note

def _orig_buttons(data, ids):
    urls={str(s.get("id")):str(s.get("url")) for s in (data.get("sources") or []) if isinstance(s,dict) and str(s.get("url") or "").startswith(("http://","https://"))}
    out=[]
    seen=set()
    for sid in ids:
        if sid in seen: continue
        seen.add(sid)
        if sid in urls:
            out.append(f'<a class="fp-btn fp-btn--ghost" href="{_e(urls[sid])}" target="_blank" rel="noopener noreferrer">打开原始文件 {_e(sid)} ↗</a>')
    return ('<div class="fp-actions" style="margin-top:10px">'+''.join(out)+'</div>') if out else ''

def _premarket(data):
    out=[]
    for p in data.get("premarket_verification") or []:
        if isinstance(p, dict): out.append(f'<div class="fp-card"><h3>{_e(p.get("category") or "验证")}</h3><p>{_e(p.get("evidence") or "—")}</p><p class="fp-small">等级 {_e(p.get("grade") or "—")} · {_e(p.get("status") or "—")}</p></div>')
    summ='<div class="fp-card" style="margin-bottom:12px"><h3>公开审评摘要中的工程验证（中文解读）</h3><ul class="fp-unknowns"><li>非临床/台架：审评摘要记录 12 项猪研究、49 只动物，全部达到验收标准（SSED 第 VIII 节）。</li><li>导管台架：8 类验证全部通过——外观、尺寸、13.1 Fr 鞘管使用条件、电气、弯曲、压降、拉伸（ISO 10555-1:2013）与腐蚀。</li><li>FARASTAR 连接电缆：4 项测试通过；发生器电气安全（IEC 60601-1 Ed3.2）、EMC（IEC 60601-1-2 Ed4.1）及系统验证/确认通过。</li><li>生物相容性：12 项测试通过；EO 灭菌 ISO 11135，SAL 10^-6；包装/生物负载通过。</li><li class="fp-small">注：公开摘要的逐项原始数值与验收限值尚未完整提取，需以 SSED 原件为准。</li></ul></div>'
    return summ + '<details class="fp-fact"><summary>查看原始英文验证记录（FDA SSED/审评字段）</summary><div class="fp-fact-body"><div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">尚未整理。</p>') + '</div></div></details>' + _orig_buttons(data, ["S04","S05"])

def _trials(data):
    out=[]; raw=[]
    for t in data.get("clinical_trials") or []:
        if not isinstance(t, dict): continue
        eff=t.get("primary_effectiveness") or {}; saf=t.get("primary_safety") or {}
        acr=str(t.get("acronym") or "")
        if "ADVANTAGE" in acr.upper():
            out.append('<div class="fp-card" style="border-color:var(--fp-accent)"><h3>ADVANTAGE AF 临床研究 Phase 1（中文解读） · NCT05443594</h3><p><b>定位</b>：PMA P230030/S007 持续性 AF 标签扩展的支持性研究。</p><p><b>设计</b>：前瞻性、单臂、开放标签、多中心，无活性对照；有效性性能目标 40%，安全性性能目标 12%；12 个月随访。入组 355 例，其中治疗 260 例、导入 79 例。</p><p><b>证据边界</b>：单臂无对照，不能替代随机对照试验；结果用于支持标签扩展，不等同于与其他 PFA/热消融产品的头对头优效结论。</p></div>')
        elif "ADVENT" in acr.upper():
            out.append('<div class="fp-card" style="border-color:var(--fp-accent)"><h3>ADVENT 关键性随机对照研究（中文解读） · NCT04612244</h3><p><b>设计</b>：前瞻性、多中心、随机、单盲、贝叶斯自适应非劣效设计；80 例导入 + 626 例随机（313 例 PFA vs 313 例热消融；RFA 或冷冻球囊）。</p><p><b>主要有效性</b>：12 个月治疗成功（MITT 人群）73.3% vs 71.3%（贝叶斯后验均值；95% 可信区间 68.1–78.1% vs 66.0–76.3%）；原始比例 204/305 vs 194/302；15% 非劣效界值，SSED 认为非劣效成立。</p><p><b>主要安全性</b>：MITT 复合安全终点，PFA 6/305 vs 热消融 4/302；8% 非劣效界值，后验概率 >0.999 > 预设 0.966（SSED）；CT.gov 结果计数与 SSED 叙述一致。</p><p><b>边界</b>：ADVENT 是 FARAPULSE 系统级研究，不能等同于单一 31 mm 型号的独立临床结果；不能外推至未纳入或随访不完整患者；原始 SSED 为阵发性 AF（PAF），持续性 AF 标签扩展需见 P230030/S007。</p></div>')
        raw.append(f'<div class="fp-card"><h3>{_e(t.get("acronym") or t.get("nct") or "试验")} · {_e(t.get("nct") or "")}</h3><p>{_e(t.get("title") or "")}</p><p><b>设计</b>：{_e(t.get("design") or "—")}</p><p><b>入组</b>：{_e(t.get("enrollment") or "—")} · <b>状态</b>：{_e(t.get("status") or "—")}</p><p><b>主要有效性</b>：{_e(eff.get("result") or eff.get("endpoint") or "—")}</p><p><b>主要安全性</b>：{_e(saf.get("endpoint") or "—")} {_e(saf.get("events") or saf.get("result") or "")}</p><p class="fp-small">局限：{_e(_clean(t.get("limitations") or "—"))} · 来源 {_src_links(_clean(t.get("sources") or ""), data)}</p></div>')
    ids=[]
    for trial in data.get("clinical_trials") or []:
        if isinstance(trial, dict): ids += re.findall(r"S\d{2}", _clean(trial.get("sources") or ""))
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">暂无临床研究记录。</p>') + '</div>' + '<details class="fp-fact"><summary>查看原始英文临床试验记录</summary><div class="fp-fact-body"><div class="fp-grid">' + "".join(raw) + '</div></div></details>' + _orig_buttons(data, ids)

def _literature(data):
    out=[]; raw=[]
    out.append('<div class="fp-card" style="border-color:var(--fp-accent)"><h3>论文中文解读：PMID 40412875</h3><p><b>中文题名</b>：用于脉冲电场消融的导管与工具——五瓣式 Farawave。</p><p><b>类型与边界</b>：综述/技术介绍文献，与 FARAWAVE 产品直接相关，但不是 ADVENT 主要临床报告，不能据此建立单一 31 mm 型号的疗效或安全性结论。</p><p class="fp-small">原始英文题录：Catheters and Tools with Pulsed Field Ablation: Pentaspline Farawave · Card Electrophysiol Clin. 2025 · PMID 40412875 · 点击上方/下方 PubMed 链接打开原文。</p></div>')
    for l in data.get("literature") or []:
        if isinstance(l, dict):
            pmid=l.get("pmid") or ""
            link=f'<a href="https://pubmed.ncbi.nlm.nih.gov/{_e(pmid)}/" target="_blank" rel="noopener noreferrer">PMID {_e(pmid)} ↗</a>' if pmid else ''
            raw.append(f'<div class="fp-card"><h3>{_e(l.get("title") or "—")}</h3><p class="fp-small">{_e(l.get("journal") or "")} · {_e(l.get("authors") or "")}</p><p>类型/关系：{_e(l.get("relation") or "—")}</p><p class="fp-small">{link} · 等级 {_e(l.get("grade") or "—")} · 来源 {_src_links(l.get("source") or "", data)}</p></div>')
    for p in data.get("patent_candidates") or []:
        if isinstance(p, dict):
            pub=str(p.get("publication_number") or "")
            if pub == "WO2018201037A1":
                out.append('<div class="fp-card" style="border-color:var(--fp-accent)"><h3>专利中文解读：WO2018201037A1</h3><p>公开文本涉及向心内膜组织递送脉冲电场消融能量的系统、装置与方法；与 FARAWAVE 的篮状/花瓣可展开结构存在技术平行，但专利文本未点名 FARAWAVE，属于<b>候选相关</b>，尚未确认产品实施，也不构成 FTO 结论。</p><p class="fp-small">原始英文标题、公开号、状态与专利链接见下方原始记录。</p></div>')
            elif "US10172673" in pub:
                out.append('<div class="fp-card" style="border-color:var(--fp-accent)"><h3>专利中文解读：US10172673B2</h3><p>公开文本涉及脉冲电场消融的电极结构与应用；与 FARAWAVE 相关但未在文本中直接点名该产品，属于候选相关专利，需结合权利要求逐项分析，不能据此认定产品实施或侵权。</p><p class="fp-small">原始英文标题、公开号、状态与专利链接见下方原始记录。</p></div>')
            raw.append(f'<div class="fp-card"><h3>{_e(p.get("publication_number") or "候选专利")} · {_e(p.get("assignee") or "")}</h3><p>{_e(p.get("title") or "")}</p><p class="fp-small">关系：{_e(p.get("relation_to_product") or "候选相关")} · 状态：{_e(p.get("status") or "—")} · 等级 {_e(p.get("evidence_grade") or "—")}</p><p class="fp-small"><a href="{_e(p.get("url") or "#")}" target="_blank" rel="noopener noreferrer">打开专利原件 ↗</a></p></div>')
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">暂无专利/论文记录。</p>') + '</div>' + '<details class="fp-fact"><summary>查看原始英文论文与专利记录</summary><div class="fp-fact-body"><div class="fp-grid">' + "".join(raw) + '</div></div></details><p class="fp-note">专利仅为候选关系，不等同于 FTO 或侵权结论；论文关系区分直接相关、背景与独立验证。</p>'

def _postmarket(data):
    pm=data.get("postmarket_maude") or {}
    a=pm.get("maude_31mm_analysis") or {}
    ets=a.get("event_type") or {}
    _etmap={"Malfunction":"故障","Injury":"伤害","Death":"死亡","Other":"其他"}
    ets_zh=" · ".join(f"{_etmap.get(k,k)}（{k}）{v}" for k,v in (ets or {}).items()) if isinstance(ets,dict) else "—"
    out=[f'<div class="fp-alert"><b>读法警示</b>：报告数不等于发生率；没有分母，不能计算故障率。宽口径包含所有 FARAWAVE 品牌变体与报告类型，不是单一型号计数（查询日期 2026-12-19）。</div>']
    out.append(f'<div class="fp-grid" style="margin-top:12px"><div class="fp-card"><h3>宽口径品牌检索</h3><p>总数 <b>{_e(pm.get("total_at_query") or "—")}</b>；包含所有 FARAWAVE 品牌变体与报告类型，不是单一型号计数。</p></div><div class="fp-card"><h3>31 mm 品牌词分析</h3><p>总数 <b>{_e(a.get("total") or "—")}</b> · 事件类型：{_e(ets_zh)}</p><p class="fp-small">精确 UDI 命中 {_e(a.get("udi_exact_target") or "—")}；这是报告记录，不是发生率。</p></div></div>')
    _yc=a.get("year_counts") or {}; _tp=a.get("top_product_problems") or {}
    _tpm={"Adverse Event Without Identified Device or Use Problem":"未识别设备或使用问题的不良事件","Entrapment of Device":"装置嵌顿","Off-Label Use":"超说明书使用","Detachment of Device or Device Component":"装置或组件脱落","Improper Flow or Infusion":"流量/灌注异常","Material Twisted/Bent":"材料扭曲/弯曲","Fluid/Blood Leak":"液体/血液泄漏","Positioning Failure":"定位失败","Material Integrity Problem":"材料完整性问题","Device Contamination with Chemical or Other Material":"器械被化学或其他物质污染"}
    _ycs=" · ".join(f"{_e(k)}：{_e(v)}" for k,v in sorted(_yc.items())) if isinstance(_yc,dict) else "—"
    _tpl="".join(f'<li>{_e(_tpm.get(k,k))}（{_e(v)}）</li>' for k,v in list((_tp or {}).items())[:6]) if isinstance(_tp,dict) else ""
    out.append(f'<div class="fp-grid" style="margin-top:12px"><div class="fp-card"><h3>年度分布</h3><p>{_ycs}</p><p class="fp-small">按 FDA MAUDE 31 mm 品牌词检索的年度报告数；不是发生率。</p></div><div class="fp-card"><h3>主要问题（Top 6）</h3><ul class="fp-unknowns">{_tpl}</ul><p class="fp-small">一条报告可有多个问题；未识别设备/使用问题类占比较高，不应直接归因于器械故障。</p></div></div>')
    _kw=a.get("keyword_narrative_counts") or {}
    _kwm={"perforat":"穿孔相关词","tamponad":"心包填塞相关词","stroke":"卒中","death":"死亡","crack":"裂纹","fracture":"断裂","electrode":"电极","disconnect":"连接断开","phrenic":"膈神经","thromb":"血栓","steam pop":"蒸汽爆裂","coronary spasm":"冠状动脉痉挛"}
    _kwl="".join(f'<li>{_e(_kwm.get(k,k))}（{_e(v)}）</li>' for k,v in (_kw or {}).items()) if isinstance(_kw,dict) else ""
    out.append(f'<div class="fp-card" style="margin-top:12px"><h3>叙述关键词初筛（31 mm 品牌词）</h3><ul class="fp-unknowns">{_kwl}</ul><p class="fp-small">关键词初筛不是发生率或因果结论；未去重，单条叙述可命中多个关键词。裂纹/断裂等词可与召回 Z-2278-2025 电极环问题交叉参考，但不能单独证明批次或故障率。</p></div>')
    for r in data.get("recalls") or []:
        if isinstance(r, dict):
            batches="、".join(str(b) for b in (r.get("batch_numbers") or [])[:6])
            more=len(r.get("batch_numbers") or [])-6
            if r.get("number") == "Z-2278-2025":
                out.append('<div class="fp-alert" style="margin-top:12px"><b>召回中文解读：Z-2278-2025</b><br>受影响批次使用了特定制造设备，可能导致导管远端电极环出现裂纹。公开根因类别为不合格材料/组件。措施为紧急医疗器械移除与立即行动通知（2025 年 6 月）：隔离并退回受影响产品。召回记录未提供发生率或现场失效率。</div>')
            out.append(f'<div class="fp-alert" style="margin-top:12px"><b>重点召回 {_e(r.get("number") or "")}</b> · 产品 <b>{_e(r.get("product") or "")}</b> · UDI {_e(r.get("udi_di") or "—")}<br>发起 {_e(r.get("event_date_initiated") or "—")} · 公示 {_e(r.get("event_date_posted") or "—")} · 状态 {_e(r.get("status") or "—")}<br><b>问题</b>：{_e(r.get("reason") or "—")}<br><b>公开根因类别</b>：{_e(r.get("root_cause") or "—")}<br><b>措施</b>：{_e(r.get("action") or "—")}<br><b>受影响批次（示例）</b>：{_e(batches)}{(" 等共 " + str(len(r.get("batch_numbers") or [])) + " 个") if more>0 else ""}<br><span class="fp-small">来源 {_src_links(_clean(r.get("sources") or ""), data)} · {_e(r.get("limits") or "")}</span></div>')
    return "".join(out)

def _competitors(data):
    out=[]
    for c in data.get("competitors") or []:
        if isinstance(c, dict):
            out.append(f'<div class="fp-card"><h3>{_e(c.get("competitor") or "—")}</h3><p>{_e(c.get("status") or "—")}</p><p class="fp-small">PMA {_e(c.get("pma") or "—")} · 产品码 {_e(c.get("product_code") or "—")} · 等级 {_e(c.get("evidence_grade") or "—")} · 来源 {_src_links(_clean(c.get("sources") or ""), data)}</p></div>')
    table = """<div class="fp-card" style="margin-bottom:12px"><h3>竞争产品中文对比（PulseSelect vs Volt vs 本产品）</h3><div class="fp-table-wrap"><table class="fp-table"><thead><tr><th>指标</th><th>美敦力 PulseSelect</th><th>雅培 Volt PFA</th><th>本产品 FARAWAVE 31 mm</th></tr></thead><tbody>
<tr><td>监管（PMA）</td><td>P230017（原始 2023-12-13）</td><td>P250022（原始 2025-12-19）</td><td>P230030（原始 2024-01-30）</td></tr>
<tr><td>产品码</td><td>QZI</td><td>QZI</td><td>QZI</td></tr>
<tr><td>公开结构/规格</td><td>环状导管；9 个电极；25 mm 环直径；9F 双向可调弯；总长 145 cm；阵列-轴连接处外径 9.8 Fr（3.25 mm）；固定电极间距</td><td>球囊-篮状导管；12.5F over-the-wire；8 条电极 spline；镍钛 spline 约 17.7 mm；3 个磁传感器兼容 EnSite X</td><td>5 条 spline、20 个电极（每瓣 4 个）；31 mm 完全展开直径；12F（约 4.0 mm）；115 cm；0.035 英寸导丝；篮状/花瓣状</td></tr>
<tr><td>关键临床研究</td><td>PULSED AF（NCT04198701）；前瞻性、多中心、非随机、开放标签；入组 421；分析 150 PAF + 150 PeAF</td><td>VOLT-AF IDE（NCT06223789）；前瞻性、单臂、开放标签；入组 392；治疗 320（165 PAF + 155 PeAF）</td><td>ADVENT（NCT04612244）；随机、单盲、非劣效；80 导入 + 626 随机（313 PFA vs 313 热消融）；系统级研究</td></tr>
<tr><td>主要有效性（需按原研究口径阅读）</td><td>PAF 100/150（66.7%）；PeAF 83/150（55.3%）12 个月无主要有效性失败</td><td>PAF 81.1%（95% CI 74.3–86.3）；PeAF 63.3%（95% CI 55.1–70.4）</td><td>12 个月治疗成功 73.3% vs 71.3%（PFA vs 热消融，MITT，贝叶斯后验均值；原始 204/305 vs 194/302）</td></tr>
<tr><td>主要安全性</td><td>PAF 1/150（0.7%，95% CI 0.1–4.6%）；PeAF 1/150（0.7%，95% CI 0.1–4.6%）</td><td>总体主要安全事件 1.9%；PAF 组 0/165；redo 19 例，78.5% 肺静脉保持持久隔离</td><td>复合安全终点 PFA 6/305 vs 热消融 4/302；8% 非劣效界值成立（SSED）</td></tr>
</tbody></table></div><p class="fp-note">严格口径提示：ADVENT 是随机对照（对比热消融），PULSED AF 是非随机/开放标签，VOLT-AF IDE 是单臂开放标签；研究人群（PAF vs PAF/PeAF）、终点定义与随访不同，不能直接横向比较百分比或据此宣称优效。表中数值均来自公开原始资料，具体口径见各研究原文。</p></div>"""
    ids=["S19","S20","S21","S22","S23","S24","S25"]
    return table + '<details class="fp-fact"><summary>查看原始英文竞品记录与证据链接</summary><div class="fp-fact-body"><div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">竞品数据尚未整理。</p>') + '</div></div></details>' + _orig_buttons(data, ids) + '<p class="fp-note">竞品比较需同口径；不同试验设计、人群与终点不能直接横向比较。</p>'

def _unknowns(data):
    u=data.get("unknowns") or []; c=data.get("conflicts") or []
    ul="".join(f'<li>{_e(x)}</li>' for x in u)
    cl="".join(f'<li>{_e(x if isinstance(x,str) else _clean(x))}</li>' for x in c)
    return f'<div class="fp-card"><h3>尚未公开 / 无法确认</h3><ul class="fp-unknowns">{ul or "<li>暂无</li>"}</ul></div><div class="fp-card" style="margin-top:12px"><h3>来源冲突与处理</h3><ul class="fp-unknowns">{cl or "<li>暂无</li>"}</ul></div>'

def _glossary():
    return """<div class="fp-grid">
<div class="fp-card"><h3>术语与缩写</h3><ul class="fp-unknowns">
<li><b>脉冲电场消融（Pulsed Field Ablation，PFA）</b>：利用短时高压脉冲电场造成细胞膜不可逆电穿孔，从而消融心肌组织。</li>
<li><b>不可逆电穿孔（Irreversible Electroporation，IRE）</b>：电场使细胞膜形成不可恢复的纳米孔，导致细胞死亡。</li>
<li><b>上市前批准（Premarket Approval，PMA）</b>：FDA 对高风险医疗器械的上市前审批路径；P230030 为本产品所属系统的 PMA。</li>
<li><b>使用说明书（Instructions for Use，IFU）</b>：制造商提供的适应证、禁忌证、操作与安全信息；本档案使用 FDA 归档版本 P230030C。</li>
<li><b>安全性与有效性数据摘要（Summary of Safety and Effectiveness Data，SSED）</b>：FDA 公开的 PMA 技术审评摘要；本档案使用 P230030B。</li>
<li><b>MAUDE</b>：FDA 制造商与用户设施器械经验数据库；本档案仅作报告计数，不能计算发生率。</li>
</ul></div>
<div class="fp-card"><h3>证据等级与核验状态</h3><ul class="fp-unknowns">
<li><b>A 级</b>：监管原件、官方注册数据或原始说明书/审评文件。</li>
<li><b>B 级</b>：同行评审论文、结构化二次研究或候选专利等线索。</li>
<li><b>C 级</b>：厂商公开产品页/公告等自述信息，需与监管原件交叉核对。</li>
<li><b>待核验</b>：尚未取得原始文件或尚未完成交叉核对；页面会明确标注，不写成已确认事实。</li>
<li>中文译文为 MedRadar 辅助翻译，原始英文标题、原始数值与原始链接保持不变；以原始文件为准。</li>
</ul></div></div>"""

def _insights(data):
    return """<div class="fp-alert" style="margin-bottom:12px"><b>研发启示：从公开证据到可验证工程判断</b><br>以下为基于已公开资料的研究判断与待验证问题，不替代厂商内部设计资料、临床指南或法规意见。</div>
<div class="fp-grid">
<div class="fp-card"><h3>1. 结构—工程映射</h3><p>公开资料显示 FARAWAVE 远端为 5 条 spline、20 个电极，且可在篮状（basket）与花瓣状（flower）之间展开；导管轴为 12F（约 4.0 mm），有效长度 115 cm，兼容 0.035 英寸导丝。工程含义是：贴靠形态、电极间距、瓣展开控制与导丝/鞘管兼容性必须作为一个系统共同验证。证据：S01、S05（见原始证据中心）。</p></div>
<div class="fp-card"><h3>2. 工程验证与审评证据</h3><p>PMA 审评摘要记录非临床/台架验证覆盖导管外观、尺寸、鞘管使用条件、电气、弯曲、压降、拉伸与腐蚀等类别，并含动物实验、生物相容性与灭菌验证。公开摘要未给出全部原始测试数值与验收限值，需在研发立项时按同口径补齐测试矩阵与限值依据。证据：S04。</p></div>
<div class="fp-card"><h3>3. 失效模式与质量边界</h3><p>召回 Z-2278-2025 指向部分批次导管远端电极环潜在裂纹，属于制造/材料/组件质量风险，而非消融算法或临床疗效问题；召回记录未给出发生率。研发与质量团队应把电极环成型、装配、检测与批次追溯纳入关键控制点。证据：S07。</p></div>
<div class="fp-card"><h3>4. 临床与标签边界</h3><p>ADVENT（NCT04612244）是 FARAPULSE 系统级随机研究，不能等同于单一 31 mm 型号的独立临床结果；P230030/S007 的持续性 AF 标签扩展有独立证据基础（ADVANTAGE AF）。进行产品对比或内部立项时，必须区分系统级证据、型号级证据与标签扩展证据。证据：S04、S08、S06。</p></div>
<div class="fp-card"><h3>5. 待验证问题</h3><ul class="fp-unknowns"><li>31 mm 与 35 mm 在真实心腔贴靠、电极接触与长期耐久性上的差异；</li><li>篮状/花瓣形态切换对消融连续性、手术时间和安全边界的影响；</li><li>与竞争 PFA 产品在相同终点、相同随访与相同人群下的对比；</li><li>召回涉及批次的实际使用数量、发生率与内部根因工程细节；</li><li>MAUDE 死亡/伤害报告的逐例因果判定与随访结局。</li></ul></div>
<div class="fp-card"><h3>6. 证据局限</h3><p>当前公开资料缺少完整 BOM、电极合金/绝缘材料、脉冲波形与软件算法、真实成本与内部公差；这些问题在不获取合法原始资料前不应以推测补全。本页与 29 条原始来源提供可核验入口，支持进一步尽职调查。</p></div>
</div>"""

SOURCE_CN = {
 "S01":"FARAWAVE 官方产品页：产品定位、篮状/花瓣形态与公开规格",
 "S02":"AccessGUDID 页面：UDI 00191506043148（直接读取受限，另有 openFDA 记录）",
 "S03":"openFDA UDI：FARAWAVE 注册标识、型号 M004PF41M401、产品码 QZI、一次性与灭菌信息",
 "S04":"FDA SSED 审评摘要（P230030B）：适应证、非临床与 ADVENT 设计/结果",
 "S05":"FDA 使用说明书（P230030C）：12F、31/35 mm、5 spline×4 电极、篮状/花瓣形态与兼容性",
 "S06":"openFDA PMA P230030：原始批准 2024-01-30 与 27 条补充申请记录",
 "S07":"FDA 召回 Z-2278-2025：M004PF41M401 电极带潜在裂纹",
 "S08":"ClinicalTrials.gov NCT04612244：ADVENT 随机研究",
 "S09":"PubMed 40412875：五瓣式 Farawave PFA 导管与工具综述",
 "S10":"Google Patents WO2018201037A1：候选专利（PFA 能量递送系统/方法）",
 "S11":"openFDA MAUDE 品牌词 FARAWAVE：5,665 条报告，宽口径，不能计算发生率",
 "S12":"MedRadar 内部只读数据库记录：FARAWAVE/FARAPULSE/P230030 事件与研究线索",
 "S13":"公开媒体报道：FDA 将 Farapulse 标签扩展至持续性 AF（背景线索）",
 "S14":"openFDA 产品分类 QZI：房颤经皮心脏消融导管，含不可逆电穿孔",
 "S15":"FDA P230030/S007 批准函：2025-07-03 标签/适应证补充批准",
 "S16":"FDA P230030/S007 SSED：ADVANTAGE AF Phase 1 支持性研究",
 "S17":"FDA S007 IFU：更新后的 FARAWAVE 说明书",
 "S18":"openFDA MAUDE 精确 31MM 品牌分析：862 条（故障 602、伤害 248、死亡 12）",
 "S19":"FDA P230017 PulseSelect SSED/批准文件：PULSED AF 支持研究",
 "S20":"openFDA PulseSelect PMA P230017 与 UDI PSCC100",
 "S21":"ClinicalTrials.gov NCT04198701：PULSED AF 研究",
 "S22":"美敦力 PulseSelect 官方产品/规格资料摘录：9 电极、25 mm 环、9F、145 cm 等",
 "S23":"同行评审论文：VOLT-AF IDE 1 年结果（392 入组、320 治疗）",
 "S24":"雅培 Volt PFA 官方临床证据页摘录：球囊-篮状、8 条活性 spline",
 "S25":"同行评审论文摘录：VOLT CE mark 球囊-篮状系统急性结果（12.5F over-the-wire）",
 "S26":"FDA SSED P230030B 全文提取：台架/动物验证表",
 "S27":"FDA P230030 批准函：2024-01-30，波士顿科学 FARAPULSE PFA",
 "S28":"FDA P230030C IFU 全文提取：12F(4mm)、31/35mm、FARADRIVE 兼容性",
 "S29":"Google Patents US10172673B2：PFA 候选专利（2019-01-08 授权）",
}

def _sources(data):
    out=[]
    def cat(s):
        st=str(s.get("type") or "").lower()
        if any(k in st for k in ("recall","maude","safety")): return "safety"
        if "patent" in st: return "patent"
        if any(k in st for k in ("pubmed","paper","literature","journal")): return "literature"
        if any(k in st for k in ("clinical","trial","registry")): return "clinical"
        if any(k in st for k in ("fda","udi","ifu","premarket","ssed","regulatory")): return "regulatory"
        return "company"
    for s in data.get("sources") or []:
        if not isinstance(s, dict): continue
        sid=str(s.get("id") or "")
        grade=str(s.get("evidence_grade") or s.get("grade") or "unknown").lower()
        gcls="fp-grade--"+("a" if grade.startswith("a") else "b" if grade.startswith("b") else "c" if grade.startswith("c") else "unknown")
        url=str(s.get("url") or "")
        title=_e("MedRadar 内部数据库记录（FARAWAVE / FARAPULSE / P230030 事件与报告）" if sid=="S12" else (s.get("title") or sid))
        title_html=f'<a href="{_e(url)}" target="_blank" rel="noopener noreferrer">{title} ↗</a>' if url.startswith(("http://","https://")) else title
        cn=SOURCE_CN.get(sid,"")
        if cn: title_html=f'<b style="display:block;font-size:12px;line-height:1.5;color:var(--fp-ink)">中文摘要：{_e(cn)}</b>' + title_html
        typ_cn = _TYPE_CN.get(str(s.get("type") or ""), str(s.get("type") or "—"))
        orig_link = f'<a class="fp-orig" href="{_e(url)}" target="_blank" rel="noopener noreferrer">打开原文 ↗</a>' if url.startswith(("http://","https://")) else ''
        _pub = url.startswith(("http://","https://"))
        _copy_url = url if _pub else "https://medradar.icu/flagship/farawave-31mm#src-" + sid
        _url_disp = url if _pub else "内部数据库（非公开，不提供外链）"
        _origin_cn = {"founder_seed+automated":"种子核验 + 自动化复核","founder_seed_manual_pending":"种子核验（人工复核待完成）","new_automated":"自动化检索","founder_seed_partial":"种子核验（部分）","existing_medradar":"MedRadar 内部数据库（非公开）","manual_web":"人工网页核验"}.get(str(s.get("origin") or ""), str(s.get("origin") or "—"))
        out.append(f'<details class="fp-src-item" data-cat="{cat(s)}" id="src-{_e(sid)}"><summary><span class="fp-src-id">{_e(sid)}</span><span class="fp-src-title">{title_html}</span><span class="fp-grade {gcls}">证据 {_e(grade.upper())}</span><span class="fp-src-meta">{_e(s.get("publisher") or "")} · {_e(typ_cn)}</span></summary><div class="fp-src-body"><p><b>中文摘要</b>：{_e(SOURCE_CN.get(sid,"—"))}</p><p><b>支持内容</b>：{_e(s.get("note") or s.get("supports") or "—")}</p><p><b>来源 / 读取状态</b>：{_e(_origin_cn)}</p><p>{orig_link} <button type="button" class="fp-orig" data-back-claim>↑ 返回上一结论</button> <button type="button" class="fp-orig" data-copy-src="{_e(sid)}" data-copy-url="{_e(_copy_url)}">复制引用</button></p>{("<p><b>PDF 页级定位</b>：" + _page_jumps(sid, data) + "</p>") if _page_jumps(sid, data) else ""}<p class="fp-small">原始链接：<span class="fp-url">{_e(_url_disp)}</span></p></div></details>')
    _srcs=[s for s in (data.get("sources") or []) if isinstance(s,dict)]
    _cc={k:sum(1 for s in _srcs if cat(s)==k) for k in ("regulatory","clinical","literature","patent","safety","company")}
    bar=f'<div class="fp-filter" role="group" aria-label="证据分类"><button type="button" data-ev="all" aria-pressed="true">全部（{len(_srcs)}）</button><button type="button" data-ev="regulatory" aria-pressed="false">监管（{_cc["regulatory"]}）</button><button type="button" data-ev="clinical" aria-pressed="false">临床（{_cc["clinical"]}）</button><button type="button" data-ev="literature" aria-pressed="false">论文（{_cc["literature"]}）</button><button type="button" data-ev="patent" aria-pressed="false">专利（{_cc["patent"]}）</button><button type="button" data-ev="safety" aria-pressed="false">安全（{_cc["safety"]}）</button><button type="button" data-ev="company" aria-pressed="false">企业/其他（{_cc["company"]}）</button><button type="button" class="fp-orig" id="fp-open-all-details">展开全部证据</button><button type="button" class="fp-orig" id="fp-close-all-details">收起全部证据</button><input type="search" id="fp-src-search" placeholder="搜索证据：SSED、召回、PulseSelect…" aria-label="搜索证据"><button type="button" class="fp-orig" id="fp-src-clear">清空搜索</button><button type="button" class="fp-orig" id="fp-copy-all-src">复制全部来源</button><span class="fp-filter-count" id="fp-filter-count" aria-live="polite"></span></div>'
    def _gc(pred):
        return sum(1 for s in _srcs if pred(str(s.get("evidence_grade") or s.get("grade") or "").lower()))
    _ca=_gc(lambda x:x.startswith("a")); _cb=_gc(lambda x:x.startswith("b")); _cc=_gc(lambda x:x.startswith("c")); _co=len(_srcs)-_ca-_cb-_cc
    summary=f'<div class="fp-alert" style="margin-bottom:10px"><b>证据总览</b>：共 {len(_srcs)} 条来源 · A 级 {_ca} · B 级 {_cb} · C 级 {_cc} · 其他 {_co}。每条来源均附中文摘要与原始链接；A 级为监管/官方原始文件，B 级为论文/候选研究等线索，C 级为厂商公开资料，待核验项单独标注。</div>'
    return summary + bar + '<div class="fp-src-list">' + ("".join(out) or '<p class="fp-muted">暂无来源。</p>') + '</div><div id="fp-src-empty" class="fp-muted" style="display:none;padding:12px 0">未找到匹配的证据，请调整关键词或切换分类。</div>'

def _original_docs(data):
    items=[]
    for s in data.get("sources") or []:
        if not isinstance(s, dict): continue
        url=str(s.get("url") or "")
        if not url.startswith(("http://","https://")): continue
        typ=_TYPE_CN.get(str(s.get("type") or ""), "原始来源")
        label=f"{s.get('id','')} · {typ}"
        items.append(f'<a class="fp-btn fp-btn--ghost" href="{_e(url)}" target="_blank" rel="noopener noreferrer">{_e(label)} ↗</a>')
    return '<div class="fp-actions" style="margin-top:0">'+''.join(items)+'</div><p class="fp-note">以上全部直接跳转到原始文件/原始网页；原始标题、原文内容与原始 PDF 均保持不变。完整来源列表及证据等级见“证据中心”。</p>'

def _faq():
    return """<div class="fp-grid">
<div class="fp-card"><h3>这是什么产品？</h3><p>波士顿科学 FARAWAVE 1.0 31 mm 脉冲电场消融（PFA）导管，5 条 spline / 20 个电极，需配合 FARASTAR 发生器、连接电缆与 FARADRIVE 可调弯鞘；原始适应证为阵发性 AF 的肺静脉隔离，依据 PMA P230030 与 ADVENT 系统级研究。</p><p class="fp-small">证据：S04、S05、S06、S08。</p></div>
<div class="fp-card"><h3>31 mm、35 mm 和 FARAWAVE NAV 有什么区别？</h3><p>本页目标为 31 mm，REF <b>M004PF41M401</b>、UDI-DI 00191506043148；35 mm 是另一型号（REF M004PF41M402）；FARAWAVE NAV 是后续/平行系统家族成员，不等同于本型号。三者不能混用参数、临床或召回数据。</p></div>
<div class="fp-card"><h3>ADVENT 和 ADVANTAGE AF 有什么不同？</h3><p>ADVENT 是 PAF 随机对照非劣效研究（FARAPULSE 系统 vs 热消融），是系统级证据；ADVANTAGE AF Phase 1 是持续性 AF 标签扩展（P230030/S007）支持性单臂研究，不能替代随机对照。</p></div>
<div class="fp-card"><h3>召回 Z-2278-2025 是什么问题？</h3><p>部分受影响批次的导管远端电极环可能因特定制造设备产生裂纹；公开根因类别为不合格材料/组件，措施为紧急医疗器械移除与退回。召回记录未给出发生率或现场失效率。</p></div>
<div class="fp-card"><h3>证据等级如何阅读？</h3><p>A 级 = 监管原件/官方注册数据/原始说明书或审评文件；B 级 = 同行评审论文、结构化二次研究或候选专利线索；C 级 = 厂商公开资料；待核验 = 尚未取得原始文件或完成交叉核对。全部 29 条来源可直接跳转原文。</p></div>
<div class="fp-card"><h3>页面上的中文是官方译本吗？</h3><p>不是。中文为 MedRadar 辅助翻译与中文知识整理，不是 FDA 或制造商官方中文译本；原始英文标题、数值、链接与原始文件全部保留，决策时以原始文件为准。</p></div>
</div>"""

def _model_scope(data):
    return """<div class="fp-grid">
<div class="fp-card"><h3>本页目标型号：FARAWAVE 1.0 31 mm</h3><p>产品编号（REF）<b>M004PF41M401</b>；UDI-DI <b>00191506043148</b>；所属系统 PMA <b>P230030</b>。本页所有“目标导管”表述均指此型号。</p></div>
<div class="fp-card"><h3>同家族 35 mm：另一型号</h3><p>公开资料显示同家族另有 35 mm 规格（REF M004PF41M402）。本页不把 35 mm 的参数、临床结果或召回批次混入 31 mm 目标型号；需要单独核对。</p></div>
<div class="fp-card"><h3>FARAWAVE NAV：系统家族成员</h3><p>监管补充文件中出现 FARAWAVE NAV；它是后续/平行的系统家族成员，不等同于本页 M004PF41M401 31 mm 型号。其差异与适用性需单独核验。</p></div>
<div class="fp-card"><h3>系统级证据 ≠ 单型号证据</h3><p>ADVENT 评价的是 FARAPULSE 系统；FARASTAR 发生器、连接电缆、FARADRIVE 可调弯鞘是配套对象，不是目标导管本身。系统级结果需与型号级证据分开表述。</p></div>
</div>"""

def _team_actions():
    return """<div class="fp-grid">
<div class="fp-card"><h3>研发工程师行动清单</h3><ul class="fp-unknowns">
<li>明确区分 31 mm 与 35 mm，逐项对照本目标型号 REF M004PF41M401 的公开参数与适用条件。</li>
<li>把篮状/花瓣形态展开、电极间距、贴靠稳定性、导丝与鞘管兼容性列入设计输入与台架验证矩阵。</li>
<li>按 SSED 公开的 8 类台架项目（外观、尺寸、鞘管使用条件、电气、弯曲、压降、拉伸、腐蚀）建立对标清单，并补齐验收限值与原始测试方法。</li>
<li>向原始资料核对脉冲波形、脉宽、间隔、电极时序等未公开参数；公开资料未披露的内容不写成设计事实。</li>
<li>将系统级证据与型号级证据分开记录，避免把 FARASTAR/FARADRIVE 配套性能记为目标导管本体性能。</li>
</ul></div>
<div class="fp-card"><h3>注册工程师行动清单</h3><ul class="fp-unknowns">
<li>核对 P230030 原始批准（2024-01-30）、S007（2025-07-03）等补充申请与适应证/标签边界。</li>
<li>区分原始 PAF 适应证与后续持续性 AF 标签扩展，保留各自支持研究（ADVENT vs ADVANTAGE AF）与批准文件。</li>
<li>确保每个监管结论回到 SSED、IFU、批准函或 FDA 数据库原始记录；中文译文标注为 MedRadar 辅助翻译，以英文原件为准。</li>
<li>核对 UDI-DI 00191506043148、REF M004PF41M401、PMA P230030、产品码 QZI 与召回 Z-2278-2025 的一致性。</li>
<li>任何“非劣效/优效/系统级”结论按原始研究设计与终点表述，不扩大标签或人群范围。</li>
</ul></div>
<div class="fp-card"><h3>质量工程师行动清单</h3><ul class="fp-unknowns">
<li>将远端电极环成型、材料/组件来料、装配、检测与批次追溯纳入关键质量控制点。</li>
<li>建立召回 Z-2278-2025 的批次字段、隔离与退回流程，并区分召回记录与发生率/现场失效率。</li>
<li>MAUDE 报告数只作信号线索：31MM 862 条（故障 602、伤害 248、死亡 12）与宽口径 5,665 条均没有暴露分母，不能计算发生率。</li>
<li>对不良事件逐例核对 UDI、事件类型、产品问题与随访因果，避免将“报告”误读为“已证实因果”。</li>
<li>以原厂 SSED/IFU 与 FDA 召回/MAUDE 原文交叉核验，不依据二手媒体作质量结论。</li>
</ul></div>
<div class="fp-card"><h3>产品经理 / 战略负责人行动清单</h3><ul class="fp-unknowns">
<li>对比 PulseSelect、Volt、FARAWAVE 时坚持同口径：研究设计、入组人群、终点定义与随访必须先对齐。</li>
<li>理解系统锁定关系：FARAWAVE 导管需 FARASTAR 发生器/连接电缆，FARADRIVE 可调弯鞘为配套，不是独立可替换耗材。</li>
<li>关注标签扩展（持续性 AF）与真实临床工作流、培训成本、并发症与召回对商业采用的影响。</li>
<li>本页列出的未知问题可直接作为内部立项或尽调清单；原始证据入口与 PDF 报告支持团队评审。</li>
</ul></div>
</div><p class="fp-note">以上为基于公开证据的研究与行动建议，不构成临床、法规或法律意见；所有重要结论请回到原始文件核验。</p>"""

def _china_implications(data):
    rows=data.get("china_implications") or []
    out=[]
    for it in rows:
        if isinstance(it,dict):
            out.append(f'<div class="fp-card"><h3>{_e(it.get("area") or "启示")}</h3><p>{_e(it.get("advice") or "—")}</p><p class="fp-small">依据 {_src_links(_clean(it.get("basis") or ""), data)}</p></div>')
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">尚未整理中国研发启示。</p>') + '</div><p class="fp-note">以上为基于公开资料的中国研发、注册与质量启示，不构成法规或商业建议；需结合中国临床与法规要求另行验证。</p>'

def _materials(data):
    m=data.get("components_materials") or {}
    disc=m.get("disclosed") or []; unk=m.get("unknown") or []
    trans={"5 splines × 4 electrodes = 20 electrodes (IFU)":"5 条 spline × 4 个电极 = 20 个电极（IFU）","basket partial and flower full deployment (IFU)":"篮状部分展开与花瓣状完全展开（IFU）","12F shaft; 31/35 mm deployed diameter (IFU)":"12F 导管轴；31/35 mm 展开直径（IFU）","contains cobalt; CAS 7440-48-4 (IFU)":"含钴（CAS 7440-48-4，IFU）","radiopaque marker and radiopaque tip (IFU)":"不透射线标记与不透射线头端（IFU）","one sterile catheter; ETO sterilization (IFU/UDI)":"单根无菌导管；环氧乙烷（ETO）灭菌（IFU/UDI）","single use (IFU/UDI)":"一次性使用（IFU/UDI）","full BOM":"完整物料清单（BOM）","electrode material alloy/composition and thickness":"电极材料合金成分与厚度","insulation materials and layer stack":"绝缘材料与层叠结构","generator waveform voltage/pulse width/duration/energy":"发生器波形电压/脉宽/持续时间/能量","software/firmware algorithms":"软件/固件算法","manufacturing tolerances and internal acceptance limits":"制造公差与内部验收限值"}
    dl="".join(f'<li>{_e(trans.get(str(x),str(x)))}</li>' for x in disc)
    ul="".join(f'<li>{_e(trans.get(str(x),str(x)))}</li>' for x in unk)
    return f'<div class="fp-grid"><div class="fp-card"><h3>公开材料与结构信息</h3><ul class="fp-unknowns">{dl or "<li>尚未整理</li>"}</ul></div><div class="fp-card"><h3>未公开的材料与工艺细节</h3><ul class="fp-unknowns">{ul or "<li>暂无</li>"}</ul></div></div><p class="fp-note">公开材料信息来自 IFU/UDI；完整 BOM、合金成分、绝缘层叠与制造公差未公开，不以推测补齐。IFU 仅提示含钴，不提供完整材料成分表。</p>'

def _commercial(data):
    c=data.get("commercial") or {}
    company=str(c.get("company") or "—")
    tr={"manufacturer/recall firm; product page commercial positioning; PMA and UDI records":"制造商/召回企业；产品页商业定位；PMA 与 UDI 记录",
        "partial; SEC EDGAR and investor materials pending":"部分核验；SEC EDGAR 与投资者材料待查",
        "acquisition date/consideration of Farapulse by Boston Scientific (requires press release/SEC)":"Farapulse 被波士顿科学收购的日期与对价（需新闻稿/SEC 文件）",
        "revenue/market share":"收入/市场份额","detailed hospital pricing":"医院采购价格明细"}
    verified=tr.get(str(c.get("verified") or "—"),str(c.get("verified") or "—"))
    nv=c.get("not_verified") or []; status=tr.get(str(c.get("status") or "—"),str(c.get("status") or "—"))
    nvl="".join(f"<li>{_e(tr.get(str(x),str(x)))}</li>" for x in nv)
    return f'<div class="fp-grid"><div class="fp-card"><h3>公司/申请人</h3><p>{_e(company)}</p><p class="fp-small">状态：{_e(status)}</p></div><div class="fp-card"><h3>已核验</h3><p>{_e(verified)}</p></div><div class="fp-card"><h3>未核验 / 不写成事实</h3><ul class="fp-unknowns">{nvl or "<li>暂无</li>"}</ul></div></div><p class="fp-note">商业化数据仅限已核验公开来源；收入、市场份额、确切的医院采购价格、收购对价等未取得 SEC/投资者材料或公开定价依据，不填入推测数字。</p>'

def _indications_block(data):
    ind=data.get("indications") if isinstance(data.get("indications"),dict) else {}
    if str(data.get("product_id","")).endswith("01") and ind:
        return """<div class="fp-grid"><div class="fp-card"><h3>原始批准适应证（PAF）</h3><p>2024-01-30 获 PMA P230030 批准：原始 SSED 适应证为阵发性心房颤动（PAF）的肺静脉隔离。</p><p class="fp-small">依据 S04、S06。</p></div><div class="fp-card"><h3>后续标签扩展（持续性 AF）</h3><p>S007 于 2025-07-03 批准：FARAWAVE 与 FARAWAVE NAV 导管用于：1）药物难治、复发、症状性 PAF 的肺静脉隔离；2）药物难治、症状性持续性 AF（发作持续时间 &lt; 1 年）的肺静脉及后壁隔离。依据 FDA S007 批准函与 SSED。</p><p class="fp-small">依据 S15、S16、S17。</p></div><div class="fp-card"><h3>标签边界与时间关系</h3><p>原始 PAF 与后续持续性 AF（发作 &lt; 1 年）为连续标签状态；发作持续时间 ≥ 1 年的持续性 AF 未包含在该 S007 措辞中，需另行核实后续标签。</p><p class="fp-small">依据 S06、S15、S16。</p></div></div><p class="fp-note">以上为中文解读，以 FDA SSED、批准函与 IFU 原始英文文件为准；不把原始 PAF 适应证扩大到所有持续性 AF。</p>"""
    return '<p class="fp-muted">该产品适应症信息尚未完成核验，详见原始监管文件。</p>'

def _label_safety(data):
    f=data.get("ifu_label_extract") if isinstance(data.get("ifu_label_extract"),dict) else {}
    age=data.get("advantage_af_age_boundary") if isinstance(data.get("advantage_af_age_boundary"),dict) else {}
    contra={"active systemic infection":"活动性全身感染","mechanical prosthetic heart valve through which catheter must pass":"导管必须穿过的机械人工心脏瓣膜","conditions where insertion or intracardiac manipulation is unsafe (intracardiac thrombus or myxoma, recent cardiac surgery with atriotomy, etc.)":"插管或心内操作不安全的状况（心内血栓或黏液瘤、近期伴心房切开的心脏手术等）","bleeding disorder or inability to receive heparin or acceptable alternative anticoagulation":"出血性疾病，或无法接受肝素/可接受的替代抗凝","vena cava embolic protection filter devices and/or known femoral thrombus requiring femoral approach":"腔静脉滤器装置和/或已知股静脉血栓而需股静脉入路","contraindication to invasive EP procedure (recent cardiac surgery, anatomical congenital abnormalities) or transseptal approach with intra-atrial baffle/foramen ovale patch":"有创电生理手术禁忌（近期心脏手术、解剖性先天异常），或房间隔补片/卵圆孔补片影响经房间隔入路"}
    warn={"stop ablation if EP catheter visibility compromised until visibility re-established":"若电生理导管可见性受影响，停止消融直至可见性恢复","perform only by trained physicians in fully-equipped EP lab":"仅由受过培训的医生在设备齐全的电生理实验室实施","administer appropriate peri-procedural anticoagulation":"围术期给予适当抗凝"}
    prec={"do not use devices/guidewires larger than delivery lumen specified on label":"不使用大于标签指定输送内径的器械/导丝","secure Luer fittings":"固定鲁尔接头","cardiac defibrillator with paddles available if VF after ablation":"消融后如发生室颤，备有带电极板的除颤器","limited safety/effectiveness data in patients older than 75":"原始 PAF IFU 提示 >75 岁患者安全/有效性数据有限（S007 已移除该注意事项，但不能据此推断 >75 岁安全性）","deploy/undeploy under imaging guidance":"在影像引导下展开/回收"}
    def _ul(items,mp):
        return "".join(f"<li>{_e(mp.get(str(x),str(x)))}</li>" for x in (items or []))
    age_html=""
    if age:
        age_html=f'<div class="fp-card"><h3>高龄（≥75 岁）证据边界</h3><p>ADVANTAGE AF Phase 1：入组 {_e(age.get("n_enrolled","—"))} 例、治疗 {_e(age.get("n_treatment","—"))} 例；年龄均值 {_e(age.get("age_mean_sd","—"))}（SD {_e(age.get("age_sd","—"))}），中位 {_e(age.get("age_median","—"))}，范围 {_e(age.get("age_range","—"))}。</p><p>SSED 未报告 &gt;75 岁亚组有效性/安全性结果（age75_subgroup_reported_in_ssed={_e(age.get("age75_subgroup_reported_in_ssed","—"))}）；S007 移除了“>75 岁数据有限”注意事项，但不能据此推断 >75 岁安全性。</p></div>'
    return f'<div class="fp-grid"><div class="fp-card"><h3>禁忌症（原始 PAF IFU，{_e(f.get("source","P230030C"))}）</h3><ul class="fp-unknowns">{_ul(f.get("contraindications"),contra)}</ul></div><div class="fp-card"><h3>警告</h3><ul class="fp-unknowns">{_ul(f.get("warnings"),warn)}</ul></div><div class="fp-card"><h3>注意事项</h3><ul class="fp-unknowns">{_ul(f.get("precautions"),prec)}</ul></div></div><div class="fp-grid" style="margin-top:12px">{age_html}<div class="fp-card"><h3>标签区分</h3><p>S007 持续性 AF 标签为单独文件（P230030S007D），不得与原始 PAF IFU 混用。</p><p class="fp-small">以上为中文辅助解读，以 FDA 原始 IFU/SSED 为准。</p></div></div><div class="fp-grid" style="margin-top:12px"><div class="fp-card"><h3>S007 标签变化（相对 P230030C）</h3><ul class="fp-unknowns"><li>适应证新增 LAPW（左心房后壁）隔离与 ADVANTAGE Phase 1；持续性 AF 限于发作 &lt; 1 年，不包括所有长程持续性 AF。</li><li>禁忌症仍为原始 6 组；警告基本未变（新增 EMI 条目引用 FARASTAR IFU、措辞统一）。</li><li>注意事项与原文一致，但“&gt;75 岁数据有限”条目在 S007 全文中缺失；不能据此推断 &gt;75 岁安全已确立。</li></ul></div><div class="fp-card"><h3>标签口径冲突处理</h3><ul class="fp-unknowns"><li>PMA：批准函与 openFDA 确认为 P230030；SSED 页脚一度显示 P240030，属来源伪影（P240030A URL 404）。</li><li>鞘管口径：IFU 标称 12F（约 4 mm）；SSED 台架验收写 13.1 Fr 鞘；两者并存，不互相替代（13.1 Fr 可能为测试夹具/公差验收口径）。</li><li>标签版本：原始 PAF 为 P230030C；S007 持续 AF 标签为 P230030S007D，不混用。</li></ul></div></div>'

def _paper_assoc_data():
    key = "paper-associations-v1"
    if key not in _CACHE:
        _CACHE[key] = _load_rel_json("docs/data/flagship/paper-associations-v1.json") or {}
    return _CACHE[key]

def _paper_assoc_block(fid: str) -> str:
    data = _paper_assoc_data()
    levels = data.get("association_levels") or {}
    rows = [p for p in (data.get("papers") or []) if fid in (p.get("product_ids") or [])]
    cards = []
    for p in rows:
        lv = str(p.get("association_level") or "")
        cards.append(
            '<div class="fp-card"><h3>' + _e(p.get("title") or p.get("pmid")) + '</h3>'
            + '<p class="fp-small">PMID ' + _e(p.get("pmid")) + ' · ' + _e(p.get("journal") or "—") + ' · ' + _e(p.get("date") or "—") + ' · DOI ' + _e(p.get("doi") or "—") + '</p>'
            + '<p><b>关联等级</b>：' + _e(levels.get(lv, lv or "—")) + '（' + _e(lv) + '）</p>'
            + '<p><b>适用对象</b>：' + _e(p.get("model_scope") or "—") + '</p>'
            + '<p><b>关联依据</b>：' + _e(p.get("evidence") or "—") + '</p>'
            + '<p class="fp-small"><b>原文摘要片段</b>：' + _e(p.get("excerpt") or "—") + '</p>'
            + '<p><a class="fp-orig" href="' + _e(p.get("url") or ("https://pubmed.ncbi.nlm.nih.gov/" + str(p.get("pmid")) + "/")) + '" target="_blank" rel="noopener noreferrer">PubMed 原文 ↗</a> <a class="fp-orig" href="/paper?id=' + _e(p.get("pmid")) + '">站内论文页 →</a></p></div>'
        )
    note = (data.get("product_search_notes") or {}).get(fid) if isinstance(data.get("product_search_notes"), dict) else None
    note_html = ""
    if isinstance(note, dict):
        note_html = ('<div class="fp-alert"><b>PubMed 检索边界</b>：查询 <code>' + _e(note.get("query") or "—") + '</code> · 命中 ' + _e(note.get("hits")) + ' 条（' + _e(note.get("date") or "—") + '）。' + _e(note.get("note") or "") + '</div>')
    if not cards:
        return '<div class="fp-alert"><b>当前无经核实的型号直接研究</b>：当前技术档案中的直接研究论文为空或仅含技术相关线索；不把同领域论文、其他型号研究或企业提及当作目标型号直接证据。详见“研发分析”中的论文与边界说明。</div>' + note_html
    return ('<p class="fp-small">关联等级严格区分：精确型号直接研究 / 产品系列直接研究 / 技术路线 / 方法相关 / 原文提及 / 参考文献 / 同领域候选。以下条目按已核实的摘要与研究对象分级，不将产品系列、其他型号或技术相关研究冒充目标型号直接证据。</p>'
            + '<div class="fp-grid">' + "".join(cards) + '</div>' + note_html)

def paper_product_links_html(identifier: str) -> str:
    import re as _re
    digits = _re.sub(r"\D", "", str(identifier or ""))
    if not digits:
        return ""
    data = _paper_assoc_data(); levels = data.get("association_levels") or {}
    rows = [p for p in (data.get("papers") or []) if str(p.get("pmid")) == digits]
    if not rows:
        return ""
    cards = []
    for p in rows:
        for fid in p.get("product_ids") or []:
            slug = SLUGS.get(fid, "")
            title = ""
            d = _load(fid) or {}
            title = str(d.get("title_zh") or fid)
            lv = str(p.get("association_level") or "")
            cards.append(
                '<div class="fp-card"><h3><a href="/flagship/' + _e(slug) + '">' + _e(title) + ' →</a></h3>'
                + '<p><b>关联等级</b>：' + _e(levels.get(lv, lv)) + '（' + _e(lv) + '）</p>'
                + '<p><b>适用对象</b>：' + _e(p.get("model_scope") or "—") + '</p>'
                + '<p><b>关联依据</b>：' + _e(p.get("evidence") or "—") + '</p></div>'
            )
    return '<section class="card" style="margin:18px 0" id="paper-product-links"><h2>关联医疗器械与旗舰档案</h2><p class="small muted">以下关联按研究对象与摘要证据分级；产品系列/技术相关不等同于精确型号直接研究。</p><div class="fp-grid">' + "".join(cards) + '</div></section>'

def _patent_paper_data():
    key = "patent-paper-links-v1"
    if key not in _CACHE:
        _CACHE[key] = _load_rel_json("docs/data/flagship/patent-paper-links-v1.json") or {}
    return _CACHE[key]

def _patent_paper_block() -> str:
    data = _patent_paper_data(); levels = data.get("association_levels") or {}
    patents = {p.get("patent_id"): p for p in (data.get("patents") or [])}
    cards = []
    for pat in data.get("patents") or []:
        pid = pat.get("patent_id") or ""
        invs = "；".join(pat.get("inventors") or []) or "未核实（不建立共同发明人关系）"
        links = [l for l in (data.get("links") or []) if l.get("patent_id") == pid]
        link_html = "".join(
            '<li>PMID ' + _e(l.get("pmid")) + ' · ' + _e(levels.get(l.get("association_level"), l.get("association_level") or "—")) + '：' + _e(l.get("basis") or "") + ' <a href="/paper?id=' + _e(l.get("pmid")) + '">论文页 →</a></li>'
            for l in links)
        cards.append(
            '<div class="fp-card"><h3>' + _e(pid) + '</h3><p><b>标题</b>：' + _e(pat.get("title") or "") + '</p>'
            + '<p><b>受让人</b>：' + _e(pat.get("assignee") or "—") + ' · <b>优先权</b> ' + _e(pat.get("priority_date") or "—") + ' · <b>公开</b> ' + _e(pat.get("publication_date") or "—") + '</p>'
            + '<p><b>发明人（已知）</b>：' + _e(invs) + '</p>'
            + '<p class="fp-small">' + _e(pat.get("inventors_status") or "") + ' · 状态：' + _e(pat.get("status") or "—") + ' · 证据等级：' + _e(pat.get("evidence_grade") or "—") + '</p>'
            + '<p><b>与产品关系边界</b>：' + _e(pat.get("relation_to_product") or "") + '</p>'
            + '<p><a class="fp-orig" href="' + _e(pat.get("url") or "#") + '" target="_blank" rel="noopener noreferrer">Google Patents ↗</a></p>'
            + ('<ul class="fp-unknowns">' + link_html + '</ul>' if link_html else "")
            + '</div>')
    disc = "".join('<li>' + _e(x) + '</li>' for x in (data.get("disclaimers") or []))
    return ('<div class="fp-alert"><b>专利—论文关联边界</b>：仅按技术术语/技术结构相关性建立线索；共同发明人、共同机构、专利引用论文必须有官方身份/原文证据，不能因姓名相同或同领域而认定。'
            + '<ul class="fp-unknowns">' + disc + '</ul></div>'
            + '<p class="fp-small">关联等级：' + " · ".join(_e(v) for v in levels.values()) + '</p>'
            + '<div class="fp-grid">' + "".join(cards) + '</div>')

def paper_patent_links_html(identifier: str) -> str:
    import re as _re
    digits = _re.sub(r"\D", "", str(identifier or ""))
    if not digits: return ""
    data = _patent_paper_data(); levels = data.get("association_levels") or {}
    patents = {p.get("patent_id"): p for p in (data.get("patents") or [])}
    rows = [l for l in (data.get("links") or []) if str(l.get("pmid")) == digits]
    if not rows: return ""
    cards = []
    for l in rows:
        pat = patents.get(l.get("patent_id")) or {}
        cards.append(
            '<div class="fp-card"><h3><a href="' + _e(pat.get("url") or "#") + '" target="_blank" rel="noopener noreferrer">' + _e(pat.get("patent_id")) + ' ↗</a></h3>'
            + '<p>' + _e(pat.get("title") or "") + '</p>'
            + '<p><b>关联等级</b>：' + _e(levels.get(l.get("association_level"), l.get("association_level"))) + '</p>'
            + '<p><b>关联依据</b>：' + _e(l.get("basis") or "") + '</p></div>')
    return '<section class="card" style="margin:18px 0" id="paper-patent-links"><h2>关联专利与边界</h2><p class="small muted">仅技术术语/技术结构相关，不是产品实施、侵权/FTO、共同发明人或引用关系结论。</p><div class="fp-grid">' + "".join(cards) + '</div></section>'

_SEARCH_FLAGSHIP_HINTS = (
    ("FARAWAVE-01", ("farawave", "farapulse", "脉冲电场消融", "脉冲场消融", "pfa", "pentaspline", "五瓣", "房颤消融", "电穿孔")),
    ("06-INTELLIVUE-MX850", ("mx850", "intellivue", "飞利浦", "philips", "监护仪", "患者监护", "病人监护")),
    ("07-EVITA-V800", ("evita", "德尔格", "draeger", "dräger", "呼吸机")),
    ("05-VOLUSON-SIGNATURE-20", ("voluson", "ge healthcare", "通用电气", "妇产超声", "彩超", "超声")),
    ("08-HUGO-RAS", ("hugo", "美敦力", "medtronic", "手术机器人")),
    ("09-HARMONIC-1100", ("harmonic", "强生", "ethicon", "超声刀")),
    ("10-MASIMO-ROOT", ("masimo", "root", "脉搏血氧", "血氧")),
    ("02-MICRA-AV2", ("micra", "无导线起搏", "无导线心脏起搏")),
    ("03-TRICLIP-G4", ("triclip", "雅培", "abbott", "二尖瓣夹")),
    ("04-EVOQUE", ("evoque", "edwards", "爱德华", "肺动脉瓣")),
)

def flagship_search_suggestions_html(query: str) -> str:
    q = str(query or "").casefold()
    if not q:
        return ""
    hits = []
    for fid, hints in _SEARCH_FLAGSHIP_HINTS:
        if any(h.casefold() in q for h in hints):
            hits.append(fid)
    if not hits:
        return ""
    cards = []
    for fid in hits[:4]:
        slug = SLUGS.get(fid, "")
        d = _load(fid) or {}
        title = str(d.get("title_zh") or fid)
        cards.append(
            '<div class="fp-card"><h3><a href="/flagship/' + _e(slug) + '">' + _e(title) + ' →</a></h3>'
            + '<p class="fp-small">旗舰技术档案（基础档案，不宣称 18/18 完整）</p>'
            + '<p><a class="fp-orig" href="/flagship/' + _e(slug) + '">进入旗舰档案 →</a></p></div>')
    return ('<section class="card" style="margin:18px 0" id="search-flagship-suggestions">'
            + '<h2>相关旗舰技术档案</h2><p class="small muted">按查询词与企业/技术别名匹配；这是进入旗舰档案的入口，不替代公司/论文/产品检索结果。</p>'
            + '<div class="fp-grid">' + "".join(cards) + '</div></section>')

def inject_flagship_search_suggestions(html: str, query: str) -> str:
    block = flagship_search_suggestions_html(query)
    if not block or 'id="search-flagship-suggestions"' in html:
        return html
    if "</main>" in html:
        return html.replace("</main>", block + "</main>", 1)
    if "<footer" in html:
        return html.replace("<footer", block + "<footer", 1)
    return html + block

def _sections(data):
    ident=_identity(data)
    groups=[
        ("A · 产品概览",[("fp-overview","产品概览"),("fp-scope","型号与对象区分"),("fp-indications","适应症与标签边界"),("fp-faq","研发速答"),("fp-identity","精确身份"),("fp-origdocs","原始文件直达"),("fp-glossary","术语与证据等级")]),
        ("B · 技术与结构",[("fp-visual","产品外观与结构"),("fp-specs","技术参数数据库"),("fp-materials","材料与公开 BOM 边界"),("fp-system","系统与配套"),("fp-principle","工作原理")]),
        ("C · 监管与工程验证",[("fp-timeline","技术演进与监管"),("fp-premarket","工程验证与 FDA 审评")]),
        ("D · 临床与上市后风险",[("fp-trials","临床证据"),("fp-label","IFU 禁忌/警告与高龄边界"),("fp-postmarket","上市后风险与召回")]),
        ("E · 竞争与技术演进",[("fp-papers","相关论文与关联等级"),("fp-patent-links","专利—论文关联"),("fp-literature","专利与论文"),("fp-competitors","竞争产品"),("fp-commercial","商业化与市场边界"),("fp-insights","研发启示"),("fp-actions","团队行动清单"),("fp-china","中国研发启示"),("fp-unknowns","未知与争议")]),
        ("F · 原始证据库",[("fp-page-loc","证据页码精准定位"),("fp-evidence","原始证据中心")]),
    ]
    toc="".join('<div class="fp-navgroup"><b>'+_e(group)+'</b>'+''.join(f'<a href="#{sid}">{label}</a>' for sid,label in items)+'</div>' for group,items in groups)
    body=[]
    is_fara = str(data.get("product_id", "")).endswith("01")
    overview_title = "FARAWAVE 1.0 · 31 mm Pulsed Field Ablation Catheter" if is_fara else (data.get("title_zh") or data.get("title_en") or "旗舰产品档案")
    ind = data.get("indications") if isinstance(data.get("indications"), dict) else {}
    overview_text = ind.get("original_approval") or "具体适应证与适用范围以原始标签/监管文件为准；当前研究档案中未完成核验的内容会明确标注。"
    caveat = "FARAWAVE 1.0 31 mm 是波士顿科学 FARAPULSE PFA 系统的导管组件；ADVENT 为系统级研究，不能等同于单一 31 mm 型号的独立临床结果。未公开的工程细节不会用推测补齐。" if is_fara else "本页由已核验结构化研究数据渲染；正式公开前仍需达到研究覆盖与证据质量门槛，缺失字段不会用推测补齐。"
    body.append(_section("fp-overview","01 · 产品概览", overview_title, f'<p>{_e(overview_text)}</p><div class="fp-chips">{_id_links(data,ident)}</div><div class="fp-alert" style="margin-top:14px"><b>读这篇档案前</b>：{_e(caveat)}</div>'))
    body.append(_section("fp-scope","型号与对象区分","先确认：本页到底在讲哪一台产品", _model_scope(data)))
    body.append(_section("fp-indications","适应症与标签边界","美国 FDA 标签适应症：PAF 与持续性 AF 边界", _indications_block(data)))
    body.append(_section("fp-faq","研发速答","工程师常问：6 个问题快速看懂", _faq()))
    body.append(_section("fp-origdocs","原始文件直达","原始文件、PDF 与官方网站", _original_docs(data)))
    body.append(_section("fp-glossary","术语与证据等级","术语、缩写与证据等级说明", _glossary()))
    body.append(_section("fp-visual","02 · 结构探索","产品外观与结构探索", _visual_block(data)))
    body.append(_section("fp-identity","03 · 精确身份","精确身份卡", _ids_table(data,ident)))
    body.append(_section("fp-specs","04 · 参数与证据","核心参数数据库", _specs_table(data)))
    body.append(_section("fp-materials","材料与公开 BOM 边界","材料、结构与未公开工艺边界", _materials(data)))
    body.append(_section("fp-system","05 · 系统与配套","产品结构与配套系统", _components(data)))
    body.append(_section("fp-principle","06 · 工作原理","技术原理与工作流程", _principle(data)))
    body.append(_section("fp-timeline","07 · 技术演进","产品技术演进时间轴", _timeline(data)))
    body.append(_section("fp-premarket","08 · 工程验证","工程验证与 FDA 审评", _premarket(data)))
    body.append(_section("fp-trials","09 · 临床证据","临床证据：ADVENT / ADVANTAGE AF", _trials(data)))
    body.append(_section("fp-label","10 · IFU 标签安全信息","IFU 禁忌症、警告、注意事项与高龄证据边界", _label_safety(data)))
    body.append(_section("fp-papers","相关论文与关联等级","目标型号 / 产品系列 / 技术路线论文关联", _paper_assoc_block("FARAWAVE-01")))
    body.append(_section("fp-patent-links","专利—论文关联","专利—论文关联等级与边界", _patent_paper_block()))
    body.append(_section("fp-literature","10 · 专利与论文","专利与学术研究", _literature(data)))
    body.append(_section("fp-postmarket","11 · 上市后安全","上市后风险与重点召回 Z-2278-2025", _postmarket(data)))
    body.append(_section("fp-competitors","12 · 竞争格局","竞争产品与技术路线", _competitors(data)))
    body.append(_section("fp-commercial","商业化与市场边界","商业化、收入与市场信息核验边界", _commercial(data)))
    body.append(_section("fp-insights","研发启示","研发启示：从公开证据到可验证工程判断", _insights(data)))
    body.append(_section("fp-actions","团队行动清单","面向研发 / 注册 / 质量 / 产品的行动清单", _team_actions()))
    body.append(_section("fp-china","中国研发启示","中国研发、注册与质量启示", _china_implications(data)))
    body.append(_section("fp-unknowns","13 · 未知与争议","未知与争议", _unknowns(data)))
    body.append(_section("fp-page-loc","14 · 证据页码定位","原始 PDF 页码精准定位（#page=N）", _page_locators(data)))
    body.append(_section("fp-evidence","15 · 证据中心","原始证据中心", _sources(data)))
    return f'<a class="fp-skip" href="#fp-main">跳到正文</a><div class="fp-layout"><aside class="fp-side" aria-label="本页目录"><b>本页目录</b>{toc}</aside><div class="fp-main" id="fp-main"><details class="fp-mobile-toc"><summary>本页目录 / 章节</summary>{toc}</details>{"".join(body)}</div></div>'

PRODUCT_JS = r'''<script>
(function(){
  var root=document.querySelector('.fp'); if(!root) return;
  var modeBtns=root.querySelectorAll('[data-depth]'); var sections=Array.from(root.querySelectorAll('.fp-section'));
  var visible={brief:['fp-overview','fp-scope','fp-indications','fp-faq','fp-specs','fp-postmarket','fp-origdocs'],study:['fp-overview','fp-scope','fp-visual','fp-identity','fp-specs','fp-materials','fp-system','fp-principle','fp-trials','fp-label','fp-postmarket','fp-competitors','fp-insights','fp-actions','fp-china','fp-papers','fp-patent-links','fp-page-loc','fp-evidence']};
  function setDepth(mode){
    modeBtns.forEach(function(b){b.setAttribute('aria-pressed', b.dataset.depth===mode?'true':'false');});
    sections.forEach(function(s){ s.hidden = mode!=='all' && !(visible[mode]||[]).includes(s.id); });
    root.querySelectorAll('.fp-side a,.fp-mobile-toc a').forEach(function(a){ var sec=document.getElementById((a.getAttribute('href')||'').slice(1)); a.hidden=sec?!!sec.hidden:false; });
  }
  modeBtns.forEach(function(b){ b.addEventListener('click',function(){setDepth(b.dataset.depth);}); });
  root.querySelectorAll('a[href^="#"]').forEach(function(a){ a.addEventListener('click',function(){ var h=a.getAttribute('href')||''; if(h.indexOf('#src-')===0){ var s=a.closest('.fp-section'); if(s) lastClaim='#'+s.id; } else if(h.indexOf('#fp-')===0){ lastClaim=h; } var id=h.slice(1); var t=document.getElementById(id); while(t){ if(t.classList && t.classList.contains('fp-section') && t.hidden){ setDepth('all'); break; } t=t.parentElement; } }); });
  var fbtns=root.querySelectorAll('[data-ev]'); var items=root.querySelectorAll('.fp-src-item'); var count=document.getElementById('fp-filter-count'); var _evcat='all'; var sq=document.getElementById('fp-src-search');
  function setFilter(cat){
    _evcat=cat;
    fbtns.forEach(function(b){b.setAttribute('aria-pressed', b.dataset.ev===cat?'true':'false');});
    var q=(sq && sq.value ? sq.value.trim().toLowerCase() : '');
    var n=0; items.forEach(function(el){ var inCat=(cat==='all'||el.dataset.cat===cat); var inText=(!q || (el.textContent||'').toLowerCase().indexOf(q)>=0); var on=inCat&&inText; el.hidden=!on; if(on)n++; });
    if(count) count.textContent='显示 '+n+' / '+items.length+' 条';
    var _empty=document.getElementById('fp-src-empty'); if(_empty) _empty.style.display=n===0?'block':'none';
  }
  fbtns.forEach(function(b){ b.addEventListener('click',function(){setFilter(b.dataset.ev);}); });
  if(sq) sq.addEventListener('input', function(){ setFilter(_evcat); });
  var sclr=document.getElementById('fp-src-clear'); if(sclr) sclr.addEventListener('click', function(){ if(sq){ sq.value=''; } setFilter(_evcat); if(sq) sq.focus(); });
  var call=document.getElementById('fp-copy-all-src'); if(call){ var _ct=call.textContent; call.addEventListener('click', function(){ var lines=[]; root.querySelectorAll('.fp-src-item').forEach(function(it){ var b=it.querySelector('[data-copy-src]'); if(!b) return; var ta=it.querySelector('.fp-src-title a'); lines.push(b.dataset.copySrc+' · '+(ta?ta.textContent.replace(' ↗',''):'')+' · '+(b.dataset.copyUrl||'')); }); var txt=lines.join('\n'); if(navigator.clipboard && navigator.clipboard.writeText){ navigator.clipboard.writeText(txt).then(function(){ call.textContent='已复制全部来源'; setTimeout(function(){ call.textContent=_ct; },1500); }); } else { window.prompt('复制全部来源', txt); } }); }
  var ob=document.getElementById('fp-open-all-details'), cb=document.getElementById('fp-close-all-details');
  if(ob) ob.addEventListener('click', function(){ items.forEach(function(d){ d.open=true; }); });
  if(cb) cb.addEventListener('click', function(){ items.forEach(function(d){ d.open=false; }); });
  setFilter('all');
  var sbtns=root.querySelectorAll('[data-speccat]'); var srows=root.querySelectorAll('.fp-spec-row'); var scount=document.getElementById('fp-spec-count');
  var spq=document.getElementById('fp-spec-search'); var _spcat='all';
  function setSpec(cat){
    _spcat=cat;
    sbtns.forEach(function(b){b.setAttribute('aria-pressed', b.dataset.speccat===cat?'true':'false');});
    var q=(spq && spq.value ? spq.value.trim().toLowerCase() : '');
    var n=0; srows.forEach(function(el){ var inCat=(cat==='all'||el.dataset.speccat===cat); var inText=(!q || (el.textContent||'').toLowerCase().indexOf(q)>=0); var on=inCat&&inText; el.hidden=!on; if(on)n++; });
    if(scount) scount.textContent='显示 '+n+' / '+srows.length+' 项';
    var spe=document.getElementById('fp-spec-empty'); if(spe) spe.style.display=n===0?'block':'none';
  }
  sbtns.forEach(function(b){ b.addEventListener('click',function(){setSpec(b.dataset.speccat);}); });
  if(spq) spq.addEventListener('input', function(){ setSpec(_spcat); });
  var spclr=document.getElementById('fp-spec-clear'); if(spclr) spclr.addEventListener('click', function(){ if(spq){ spq.value=''; } setSpec(_spcat); if(spq) spq.focus(); });
  var cs=document.getElementById('fp-copy-specs'); if(cs){ var _cst=cs.textContent; cs.addEventListener('click', function(){ var lines=['分类/参数	公开值与解释	适用范围/条件']; root.querySelectorAll('.fp-spec-row').forEach(function(tr){ if(tr.hidden) return; var tds=tr.querySelectorAll('td'); var arr=[]; for(var i=0;i<3;i++){ if(tds[i]) arr.push((tds[i].innerText||'').replace(/\s+/g,' ').trim()); } lines.push(arr.join('\t')); }); var txt=lines.join('\n'); if(navigator.clipboard && navigator.clipboard.writeText){ navigator.clipboard.writeText(txt).then(function(){ cs.textContent='已复制参数表'; setTimeout(function(){ cs.textContent=_cst; },1500); }); } else { window.prompt('复制参数表', txt); } }); }
  setSpec('all');
  root.querySelectorAll('[data-share]').forEach(function(b){ b.addEventListener('click', function(){ var u=new URL(location.href); u.hash=b.dataset.share; if(navigator.clipboard && navigator.clipboard.writeText){ navigator.clipboard.writeText(u.toString()).then(function(){ b.textContent='已复制'; setTimeout(function(){ b.textContent='复制本节链接'; },1500); }); } else { window.prompt('复制本节链接', u.toString()); } }); });
  modeBtns.forEach(function(b){ b.addEventListener('click', function(){ var u=new URL(location.href); u.searchParams.set('mode', b.dataset.depth); history.replaceState(null,'',u); }); });
  var _m=new URLSearchParams(location.search).get('mode'); setDepth((_m && ['brief','study','all'].indexOf(_m)>=0)?_m:'brief');
  var himg=document.getElementById('fp-hero-img');
  root.querySelectorAll('[data-heroimg]').forEach(function(b){ b.addEventListener('click', function(){ if(himg){ himg.src=b.dataset.heroimg; himg.alt=b.dataset.heroalt||himg.alt; } root.querySelectorAll('[data-heroimg]').forEach(function(x){ x.setAttribute('aria-pressed', x===b?'true':'false'); }); }); });
  var lastClaim='';
  root.querySelectorAll('a[href^="#fp-"]').forEach(function(a){ a.addEventListener('click', function(){ lastClaim=a.getAttribute('href')||''; }); });
  root.querySelectorAll('[data-back-claim]').forEach(function(b){ b.addEventListener('click', function(){ if(lastClaim){ location.hash=lastClaim; } else if(window.history.length>1){ window.history.back(); } }); });
  root.querySelectorAll('[data-copy-src]').forEach(function(b){ b.addEventListener('click', function(){ var it=b.closest('.fp-src-item'); var ta=it?it.querySelector('.fp-src-title a'):null; var t=ta?ta.textContent.replace(' ↗',''):''; var txt=b.dataset.copySrc+' · '+t+' · '+(b.dataset.copyUrl||''); if(navigator.clipboard && navigator.clipboard.writeText){ navigator.clipboard.writeText(txt).then(function(){ b.textContent='已复制'; setTimeout(function(){ b.textContent='复制引用'; },1500); }); } else { window.prompt('复制引用', txt); } }); });
  function openHashDetails(){ if(!location.hash) return; var el=document.getElementById(location.hash.slice(1)); while(el){ if(el.tagName==='DETAILS'){ el.open=true; } el=el.parentElement; } }
  window.addEventListener('hashchange', openHashDetails); openHashDetails();
  function _initBackTop(){ var _bt=document.getElementById('fp-back-top'); if(!_bt) return; function _upd(){ _bt.classList.toggle('show', window.scrollY>500); } window.addEventListener('scroll', _upd); _bt.addEventListener('click', function(){ window.scrollTo({top:0,behavior:'smooth'}); }); _upd(); } if(document.readyState==='loading'){ document.addEventListener('DOMContentLoaded', _initBackTop); } else { _initBackTop(); }
  if('IntersectionObserver' in window){ var _secs=Array.from(root.querySelectorAll('.fp-section')); var _obs=new IntersectionObserver(function(entries){ entries.forEach(function(en){ if(en.isIntersecting){ var _id=en.target.id; root.querySelectorAll('.fp-side a').forEach(function(a){ var _on=(a.getAttribute('href')==='#'+_id); a.classList.toggle('active', _on); if(_on){ a.setAttribute('aria-current','true'); } else { a.removeAttribute('aria-current'); } }); } }); },{rootMargin:'-16% 0px -72% 0px'}); _secs.forEach(function(s){ _obs.observe(s); }); }
  root.querySelectorAll('.fp-photo img').forEach(function(img){ img.addEventListener('click', function(){ window.open(img.currentSrc||img.src, '_blank', 'noopener'); }); });
  root.querySelectorAll('.fp-mobile-toc a').forEach(function(a){ a.addEventListener('click', function(){ var d=a.closest('details'); if(d) d.open=false; }); });
  var _pr=document.createElement('div'); _pr.id='fp-progress'; _pr.setAttribute('aria-hidden','true'); _pr.style.cssText='position:fixed;top:0;left:0;height:3px;width:0;background:var(--fp-accent);z-index:100;pointer-events:none'; document.body.appendChild(_pr); function _uppr(){ var d=document.documentElement; var max=(d.scrollHeight-d.clientHeight); var cur=(window.scrollY||d.scrollTop||0); _pr.style.width=(max>0?Math.min(100,Math.max(0,(cur/max)*100)):0)+'%'; } window.addEventListener('scroll', _uppr, {passive:true}); window.addEventListener('resize', _uppr); _uppr();
  var _closedBeforePrint=[]; window.addEventListener('beforeprint', function(){ _closedBeforePrint=[]; root.querySelectorAll('details').forEach(function(d){ if(!d.open){ _closedBeforePrint.push(d); d.open=true; } }); }); window.addEventListener('afterprint', function(){ _closedBeforePrint.forEach(function(d){ d.open=false; }); _closedBeforePrint=[]; });
  try{ window.addEventListener('beforeunload', function(){ try{ sessionStorage.setItem('fp-scroll-y', String(window.scrollY)); }catch(e){} }); var _nav=performance.getEntriesByType('navigation')[0]; if(_nav && _nav.type==='reload' && !location.hash){ var _sy=sessionStorage.getItem('fp-scroll-y'); if(_sy){ setTimeout(function(){ window.scrollTo(0, parseInt(_sy,10)||0); }, 80); } } }catch(e){}
})();
</script>'''


# ---------------------------------------------------------------------------
# Generic flagship product surface (FLAGSHIP-PUBLISH-001)
# Uses existing base JSON + research-package-v1 + publication-v1-zh.
# ---------------------------------------------------------------------------
_PRODUCT_CATEGORY = {
    "FARAWAVE-01": "心血管介入", "02-MICRA-AV2": "心血管介入",
    "03-TRICLIP-G4": "心血管介入", "04-EVOQUE": "心血管介入",
    "05-VOLUSON-SIGNATURE-20": "医学影像", "06-INTELLIVUE-MX850": "患者监护",
    "07-EVITA-V800": "呼吸麻醉", "08-HUGO-RAS": "外科手术",
    "09-HARMONIC-1100": "外科手术", "10-MASIMO-ROOT": "患者监护",
    # Kimi Agent02 dossiers (PR #2238): modular patient monitors.
    "11-GE-B125M": "患者监护", "12-PHILIPS-MX430": "患者监护", "13-MINDRAY-EPM10": "患者监护",
}
_CATEGORY_ORDER = ["心血管介入", "患者监护", "呼吸麻醉", "医学影像", "外科手术"]

# PHASE II flagship optimization (2026-12-23): the 200-product fleet batch shipped with every row in
# "医疗器械", so the five category chips could only ever reach the classic 10. The fleet research briefs
# carry an FDA product code; docs/data/flagship-fleet/product-code-specialty.json maps 153 of 156 codes to
# their FDA medical specialty (reference_slim.db product_code_class). Derived buckets keep the classic
# curated names where they mean the same thing (Anesthesiology→呼吸麻醉, Radiology→医学影像,
# General/Plastic→外科手术) and otherwise add their own honest domain name.
_FDA_SPECIALTY_ZH = {
    "Cardiovascular": "心血管",
    "Anesthesiology": "呼吸麻醉",
    "Radiology": "医学影像",
    "General, Plastic Surgery": "外科手术",
    "Orthopedic": "骨科",
    "Neurology": "神经",
    "Gastroenterology, Urology": "消化与泌尿",
    "Dental": "口腔",
    "Obstetrics/Gynecology": "妇产",
    "Ophthalmic": "眼科",
    "Ear, Nose, Throat": "耳鼻喉",
    "General Hospital": "通用器械",
    "Physical Medicine": "康复",
    "Clinical Chemistry": "体外诊断",
    "Hematology": "体外诊断",
    "Microbiology": "体外诊断",
    "Immunology": "体外诊断",
    "Pathology": "体外诊断",
    "Clinical Toxicology": "体外诊断",
    "Rheumatology": "风湿与免疫",
}
_SPECIALTY_MAP_CACHE: dict | None = None


def _specialty_by_code() -> dict:
    global _SPECIALTY_MAP_CACHE
    if _SPECIALTY_MAP_CACHE is None:
        try:
            p = _data_dir().parent / "flagship-fleet" / "product-code-specialty.json"
            _SPECIALTY_MAP_CACHE = json.loads(p.read_text(encoding="utf-8")).get("by_code") or {}
        except Exception:  # noqa: BLE001 - absent map falls back to curated categories
            _SPECIALTY_MAP_CACHE = {}
    return _SPECIALTY_MAP_CACHE


def category_for(fid: str, ident: Any = None) -> str:
    fixed = _PRODUCT_CATEGORY.get(fid)
    if fixed:
        return fixed
    ident = ident if isinstance(ident, dict) else {}
    codes: list[str] = []
    one = ident.get("product_code")
    if one:
        codes.append(str(one).upper())
    for x in (ident.get("product_codes") or []):
        if x:
            codes.append(str(x).upper())
    mp = _specialty_by_code()
    for code in codes:
        sp = str((mp.get(code) or {}).get("specialty") or "")
        zh = _FDA_SPECIALTY_ZH.get(sp)
        if zh:
            return zh
    return "其他"


def _flag_qs(q: str = "", cat: str = "", sort: str = "", page: int = 0) -> str:
    parts = []
    if q:
        parts.append("q=" + quote(q))
    if cat and cat not in ("全部", "all"):
        parts.append("cat=" + quote(cat))
    if sort:
        parts.append("sort=" + quote(sort))
    if page and int(page) > 0:
        parts.append("page=" + str(int(page)))
    return "/flagship?" + "&".join(parts) if parts else "/flagship"


def _flag_pager(cur: int, total: int, q: str, cat: str, sort: str) -> str:
    if total <= 1:
        return ""
    nums: list[int] = []
    for n in range(1, total + 1):
        if n == 1 or n == total or abs(n - cur) <= 2:
            nums.append(n)
    links: list[str] = []
    if cur > 1:
        links.append('<a class="fp-chip" href="' + _e(_flag_qs(q, cat, sort, cur - 1)) + '" rel="prev">← 上一页</a>')
    prev = 0
    for n in nums:
        if prev and n - prev > 1:
            links.append('<span class="fp-small" style="align-self:center">…</span>')
        if n == cur:
            links.append('<span class="fp-chip fp-chip--accent" aria-current="page">' + str(n) + '</span>')
        else:
            links.append('<a class="fp-chip" href="' + _e(_flag_qs(q, cat, sort, n)) + '">' + str(n) + '</a>')
        prev = n
    if cur < total:
        links.append('<a class="fp-chip" href="' + _e(_flag_qs(q, cat, sort, cur + 1)) + '" rel="next">下一页 →</a>')
    return ('<nav class="fp-chips fp-pager" aria-label="旗舰档案分页" style="margin:18px 0 0">'
            '<span class="fp-small" style="align-self:center">第 ' + str(cur) + ' / ' + str(total) + ' 页</span>'
            + "".join(links) + '</nav>')

def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]

def _load_rel_json(rel: str):
    try:
        return json.loads((_repo_root() / rel).read_text(encoding="utf-8"))
    except Exception:
        return None

def _load_rel_text(rel: str) -> str:
    try:
        return (_repo_root() / rel).read_text(encoding="utf-8")
    except Exception:
        return ""

def _pkg(name: str):
    key = "pkg:" + name
    if key in _CACHE:
        return _CACHE[key]
    val = _load_rel_json("docs/data/flagship/" + name + ".research-package-v1.json")
    if val is None:
        val = _load_rel_json("docs/data/flagship-fleet/" + name + ".research-package-v1.json")
    _CACHE[key] = val
    return val

def _pub_md(name: str) -> str:
    text = _load_rel_text("docs/flagship-001/" + name + "/publication-v1-zh.md")
    if not text:
        text = _load_rel_text("docs/flagship-fleet/" + name + "/publication-v1-zh.md")
    return text

def _basic_gate(name: str, data, pkg, pub=None):
    if not isinstance(data, dict) or not isinstance(pkg, dict):
        return False, ["data/package"]
    missing = []
    if name in _FLEET_IDS:
        if not (data.get("title_zh") or pkg.get("title_zh")):
            missing.append("title")
        if not (_identity(data) or pkg.get("identity")):
            missing.append("identity")
        if not (data.get("sources") or []):
            missing.append("sources<1")
        if not (pkg.get("technical_intro_zh") or data.get("device_description") or pkg.get("executive_summary_zh")):
            missing.append("technical_intro")
        if not (pub if pub is not None else _pub_md(name)):
            missing.append("publication")
        return len(missing) == 0, missing
    if not (data.get("title_zh") or pkg.get("title_zh")):
        missing.append("title")
    if not (_identity(data) or pkg.get("identity")):
        missing.append("identity")
    if len(data.get("sources") or []) < 8:
        missing.append("sources<8")
    if len(pkg.get("key_parameters") or []) < 6:
        missing.append("key_parameters<6")
    if not (pkg.get("technical_intro_zh") or data.get("device_description") or pkg.get("executive_summary_zh")):
        missing.append("technical_intro")
    if len(pkg.get("rd_questions") or []) < 1:
        missing.append("rd_questions")
    if len(pkg.get("unknowns") or []) < 1:
        missing.append("unknowns")
    if not (pub if pub is not None else _pub_md(name)):
        missing.append("publication")
    return len(missing) == 0, missing

def _basic_gate_fid(fid: str):
    return _basic_gate(fid, _load(fid), _pkg(fid))

def _is_published_fid(fid: str) -> bool:
    if fid == "FARAWAVE-01":
        return True
    ok, _ = _basic_gate_fid(fid)
    return ok

def _g_clip(value, n=90) -> str:
    s = _clean(value).strip()
    return s if len(s) <= n else s[: max(1, n - 1)] + "…"

def _g_ref(ids, data) -> str:
    if ids is None:
        return "—"
    if isinstance(ids, str):
        ids = [ids]
    out = []
    by_id = {}
    if isinstance(data, dict):
        for item in (data.get("sources") or []):
            if isinstance(item, dict) and item.get("id"):
                by_id[str(item.get("id"))] = str(item.get("title") or item.get("label") or "")
    for sid in ids:
        sid = str(sid or "").strip()
        if not sid:
            continue
        title = _clean(by_id.get(sid) or "")
        label = (title[:44] + ("…" if len(title) > 44 else "")) if title else "原始来源"
        out.append('<a class="fp-src-ref" href="#src-' + _e(sid) + '" title="查看原始来源：' + _e(title or "来源索引") + '">' + _e(label) + '</a>')
    return " ".join(out) or "—"

def _g_model_text(ident: dict) -> str:
    if ident.get("models") and isinstance(ident.get("models"), list):
        vals = []
        for m in ident.get("models"):
            if isinstance(m, dict):
                vals.append(str(m.get("model") or m.get("name") or ""))
            else:
                vals.append(str(m))
        vals = [v for v in vals if v]
        if vals:
            return " / ".join(dict.fromkeys(vals))
    for k in ("model", "model_510k", "specific_model", "udi_model_string", "brand"):
        if ident.get(k):
            return str(ident.get(k))
    return "—"

def _md_inline(s: str) -> str:
    s = html.escape(s, quote=True)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\x60([^\x60]+)\x60", r"<code>\1</code>", s)
    return s

def _md_to_html(md: str) -> str:
    out = []
    in_ul = False
    in_ol = False
    para = []
    def close_lists():
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False
    def flush_para():
        nonlocal para
        if para:
            out.append("<p>" + "<br>".join(_md_inline(x) for x in para) + "</p>")
            para = []
    for line in (md or "").splitlines():
        raw = line.rstrip()
        raw = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", raw)
        raw = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", raw)
        if raw.startswith("### "):
            flush_para(); close_lists(); out.append("<h3>" + _md_inline(raw[4:]) + "</h3>")
        elif raw.startswith("## "):
            flush_para(); close_lists(); out.append("<h2>" + _md_inline(raw[3:]) + "</h2>")
        elif raw.startswith("# "):
            flush_para(); close_lists(); out.append("<h2>" + _md_inline(raw[2:]) + "</h2>")
        elif raw.startswith("> "):
            flush_para(); close_lists(); out.append('<blockquote class="fp-note">' + _md_inline(raw[2:]) + "</blockquote>")
        elif re.match(r"^\s*[-*]\s+", raw):
            flush_para()
            if in_ol:
                out.append("</ol>"); in_ol = False
            if not in_ul:
                out.append('<ul class="fp-unknowns">'); in_ul = True
            out.append("<li>" + _md_inline(re.sub(r"^\s*[-*]\s+", "", raw)) + "</li>")
        elif re.match(r"^\s*\d+\.\s+", raw):
            flush_para()
            if in_ul:
                out.append("</ul>"); in_ul = False
            if not in_ol:
                out.append('<ol class="fp-unknowns">'); in_ol = True
            out.append("<li>" + _md_inline(re.sub(r"^\s*\d+\.\s+", "", raw)) + "</li>")
        elif raw.strip() in ("", "---", "***"):
            flush_para(); close_lists()
        else:
            close_lists(); para.append(raw.strip())
    flush_para(); close_lists()
    return "".join(out)

def _render_nested(value, depth: int = 0) -> str:
    if value is None or value == "":
        return '<span class="fp-muted">—</span>'
    if isinstance(value, str):
        return _e(value)
    if isinstance(value, (int, float, bool)):
        return _e(value)
    if isinstance(value, list):
        if not value:
            return '<span class="fp-muted">—（无公开记录）</span>'
        items = []
        for x in value:
            if isinstance(x, (dict, list)):
                items.append("<li>" + _render_nested(x, depth + 1) + "</li>")
            else:
                items.append("<li>" + _e(x) + "</li>")
        return '<ul class="fp-unknowns">' + "".join(items) + "</ul>"
    if isinstance(value, dict):
        label_map = {"status": "状态", "note": "说明", "boundary": "证据边界", "finding": "主要发现", "product_specific_studies": "产品级研究", "query": "检索式", "hits": "命中数", "direct": "直接研究", "background": "背景研究", "items": "条目", "results": "结果", "test": "测试", "acceptance": "验收标准", "result": "结果", "doc": "文件", "page": "页码"}
        rows = []
        for k, v in value.items():
            key = label_map.get(str(k), str(k))
            rows.append("<li><b>" + _e(key) + "</b>：" + (_render_nested(v, depth + 1) if isinstance(v, (dict, list)) else _e(v)) + "</li>")
        return '<ul class="fp-unknowns">' + "".join(rows) + "</ul>"
    return _e(value)

def _g_table(headers, rows) -> str:
    th = "".join("<th>" + _e(h) + "</th>" for h in headers)
    tr = "".join("<tr>" + "".join("<td>" + c + "</td>" for c in r) + "</tr>" for r in rows)
    return '<div class="fp-table-wrap"><table class="fp-table"><thead><tr>' + th + '</tr></thead><tbody>' + tr + '</tbody></table></div>'

def _g_section(sid, kicker, title, inner) -> str:
    return (f'<section class="fp-section" id="{_e(sid)}">'
            f'<div class="fp-kicker">{_e(kicker)}</div><h2>{_e(title)}</h2>{inner}</section>')

def _g_visual(data, name) -> str:
    item = _OFFICIAL_CARD_IMAGES.get(name)
    if not item and name in _FLEET_IDS:
        _media = _fleet_media_visual(SLUGS.get(name, "") or name, detail=True)
        if _media:
            return _media
    if item:
        src, alt = item
        if name == "03-TRICLIP-G4":
            caption = "FDA P230007B SSED 第2页 Figure 1（带标注的监管文件图示，不是无标注产品照片）；版权归原厂商/文件汇编者，仅作有出处的事实引用。"
        elif name == "10-MASIMO-ROOT":
            caption = "Masimo Root 操作手册 lab-9274g 封面实拍图（Root 主机、NIBP 袖带与连接线）；版权归 Masimo，仅作有出处的事实引用。"
        else:
            caption = alt + "。来源：制造商官方公开资料，原图未修改。"
        return (f'<figure class="fp-photo"><img src="{_e(src)}" alt="{_e(alt)}" loading="eager" fetchpriority="high" decoding="async"><figcaption>{_e(caption)}</figcaption></figure>')
    return ('<figure class="fp-photo fp-cover-figure">' + _cover_img(name, (data or {}).get("title_zh") if isinstance(data, dict) else name, css="fp-detail-cover", loading="eager") + '<figcaption>技术档案封面（版式视觉，非官方产品照片）；官方产品图待补，外观与技术描述依据 UDI 与官方公开资料。</figcaption></figure>')

def _g_page_locators(pkg):
    docs = pkg.get("fda_documents") or pkg.get("fda_and_safety_documents") or []
    rows = []; records = []
    for d in docs if isinstance(docs, list) else []:
        if not isinstance(d, dict): continue
        doc_id = str(d.get("doc_id") or d.get("document_id") or d.get("title") or "文件")
        dtype = str(d.get("type") or d.get("kind") or "—")
        url = str(d.get("url") or "")
        if url.lower().split("?")[0].endswith(".pdf"):
            for kp in d.get("key_pages") or []:
                if not isinstance(kp, dict): continue
                pg = kp.get("page")
                if not isinstance(pg, int): continue
                href = url + "#page=" + str(pg)
                excerpt = str(kp.get("excerpt") or kp.get("section") or "—")
                rows.append("<tr><td><b>" + _e(doc_id) + "</b><br><span class='fp-small'>" + _e(dtype) + "</span></td><td>" + _e(excerpt) + "</td><td>PDF 物理第 <b>" + str(pg) + "</b> 页</td><td><a class='fp-orig' href='" + _e(href) + "' target='_blank' rel='noopener noreferrer'>打开第 " + str(pg) + " 页 ↗</a></td></tr>")
        elif url.startswith(("http://", "https://")):
            records.append('<li><a href="' + _e(url) + '" target="_blank" rel="noopener noreferrer">' + _e(doc_id) + ' ↗</a>（' + _e(dtype) + '；官方记录页，非 PDF 物理页）</li>')
    out = ""
    if rows:
        out += '<div class="fp-table-wrap"><table class="fp-table"><thead><tr><th>监管文件</th><th>对应技术事实</th><th>位置</th><th>精准定位</th></tr></thead><tbody>' + "".join(rows) + '</tbody></table></div><p class="fp-note">页码来自技术档案登记的关键页 PDF 物理页；与印刷页码可能不同。浏览器/微信可能不自动跳页，请按“第 X 页 + 章节/摘要”核对；#page=N 为 PDF 标准参数。</p>'
    if records:
        out += '<h3>官方记录页</h3><ul class="fp-unknowns">' + "".join(records) + "</ul>"
    return out or '<p class="fp-muted">当前技术档案尚未登记可用的 PDF 物理页定位；请以原始文件与官方记录页为准。</p>'

_FLAGSHIP_CATALOG_CACHE: list | None = None


def _flagship_catalog_meta() -> list:
    """Every published flagship with slug/title/category, cached per process (used for related links)."""
    global _FLAGSHIP_CATALOG_CACHE
    if _FLAGSHIP_CATALOG_CACHE is not None:
        return _FLAGSHIP_CATALOG_CACHE
    out = []
    try:
        for r in _portfolio():
            fid = str(r.get("file") or "")
            slug = SLUGS.get(fid, "")
            if not slug or not _is_published_fid(fid):
                continue
            data = _load(fid) or {}
            pkg = _pkg(fid) or {}
            ident = _identity(data) if isinstance(data, dict) else {}
            if not ident and isinstance(pkg.get("identity"), dict):
                ident = pkg.get("identity") or {}
            title = str((r.get("title_zh") if isinstance(r, dict) else None) or data.get("title_zh") or pkg.get("title_zh") or fid)
            out.append({"fid": fid, "slug": slug, "cat": category_for(fid, ident), "title": title,
                        "curated": fid in _PRODUCT_CATEGORY})
    except Exception:  # noqa: BLE001 - related links are additive
        out = []
    _FLAGSHIP_CATALOG_CACHE = out
    return out


def _related_flagships_html(name: str, category: str) -> str:
    pairs = []
    for m in _flagship_catalog_meta():
        if m["fid"] == name or m["cat"] != category:
            continue
        pairs.append(m)
    pairs.sort(key=lambda m: (0 if m["curated"] else 1, m["slug"]))
    if not pairs:
        return ""
    items = "".join('<a class="fp-card" style="padding:10px 12px;display:block;text-decoration:none" href="/flagship/' + _e(m["slug"]) + '">'
                    '<span class="fp-small" style="display:block;color:var(--fp-muted)">' + _e(m["cat"]) + '</span>'
                    '<b style="font-size:14px">' + _e(_g_clip(m["title"], 44)) + ' →</b></a>' for m in pairs[:6])
    return ('<section id="fp-related" style="margin:26px 0 0"><h2 style="font-size:20px">同领域其他旗舰档案</h2>'
            '<p class="fp-small" style="color:var(--fp-muted)">领域：' + _e(category) + ' · 共 ' + str(len(pairs)) + ' 款其他已公开档案，按精选优先展示前 6 款</p>'
            '<div class="fp-grid" style="display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:10px">' + items + '</div></section>')


def generic_product_html(name: str) -> str:
    from .pages import layout
    data = _load(name)
    pkg = _pkg(name)
    ok, missing = _basic_gate(name, data, pkg)
    if not ok:
        raise ValueError("generic gate failed: " + ",".join(missing))
    slug = SLUGS.get(name, "")
    ident = dict(_identity(data) or {})
    for k, v in (pkg.get("identity") or {}).items():
        ident.setdefault(k, v)
    title = str(data.get("title_zh") or pkg.get("title_zh") or name)
    title_en = str(data.get("title_en") or pkg.get("title_en") or "")
    company_raw = ident.get("manufacturer") or _company(data)
    company = _company_label(company_raw)
    category = category_for(name, ident) or data.get("category") or "医疗器械"
    is_fleet_partial = name in _FLEET_IDS and str(data.get("fleet_status") or "") == "partial"
    status_label = "批量核验 · 待补证" if is_fleet_partial else "已核实基础档案"
    sources = [s for s in (data.get("sources") or []) if isinstance(s, dict)]
    kp = [p for p in (pkg.get("key_parameters") or []) if isinstance(p, dict)]
    exec_summary = str(pkg.get("executive_summary_zh") or "")
    verified = str(pkg.get("generated_at") or data.get("generated_at") or "")[:10]
    hero_fact = _g_clip(exec_summary or (pkg.get("technical_intro_zh") or [""])[0], 190)
    fact_cards = []
    for p in kp[:4]:
        pname = _g_clip(p.get("parameter") or "参数", 20)
        pval = _g_clip(p.get("value") or "—", 90)
        ev_link = _primary_evidence_link(p, data, str(p.get("parameter") or ""))
        fact_cards.append(f'<div class="fp-stat"><b>{_e(pname)}</b><span>{_e(pval)}</span>{ev_link}</div>')
    if not fact_cards:
        for k, v in list((data.get("specifications") or {}).items())[:4]:
            fact_cards.append(f'<div class="fp-stat"><b>{_e(_g_clip(k, 20))}</b><span>{_e(_g_clip(v, 90))}</span></div>')
    keygrid = "".join(fact_cards)
    hero = f'''<style>{PAGE_CSS}
</style><div class="fp">
<div class="fp-hero fp-hero--product">
<nav class="fp-crumb" aria-label="面包屑"><a href="/flagship">旗舰技术档案</a> <span aria-hidden="true">/</span> <span>{_e(title)}</span></nav>
 <div class="fp-hero-grid">
  <div class="fp-hero-copy">
   <div class="fp-eyebrow">MedRadar Intelligence · 旗舰技术档案 · {_e(category)}</div>
   <p class="fp-hero-company">{_e(company)}</p>
   <h1>{_e(title)}</h1>
   <p class="fp-sub">{_e(title_en)}</p>
   <p class="fp-small" style="margin:4px 0 0">状态：<b>{_e(status_label)}</b>{' · <b>L1 · 自动核验草稿（未人工复核）</b>' if name in _FLEET_IDS else ''} · 数据核验 {_e(verified)} · {len(sources)} 条原始来源 · 关键参数 {len(kp)} 项 · 技术档案完整保留证据边界</p>
   <p class="fp-hero-one">{_e(hero_fact)}</p>
   <div class="fp-keygrid">{keygrid}</div>
   <div class="fp-actions"><a class="fp-btn" href="#fp-specs">查看技术参数</a><a class="fp-btn fp-btn--ghost" href="#fp-principle">工作原理与结构</a><a class="fp-btn fp-btn--ghost" href="#fp-evidence">原始证据中心</a><a class="fp-btn fp-btn--ghost" href="/flagship">返回旗舰中心</a><a class="fp-btn" href="/flagship/{_e(slug)}/report.pdf">下载中文报告 PDF ↓</a><button type="button" class="fp-btn fp-btn--ghost" onclick="window.print()">打印本页</button></div>
   <div class="fp-mode" role="group" aria-label="阅读深度"><span>阅读深度</span><button type="button" data-gdepth="brief" aria-pressed="true">核心内容</button><button type="button" data-gdepth="all" aria-pressed="false">全部展开</button></div>
   <div class="fp-findings"><b>如何阅读这份基础档案</b>
     <a href="#fp-overview">→ 先看 30 秒摘要与监管身份</a>
     <a href="#fp-research">→ 再看关键研发问题与未公开边界</a>
     <a href="#fp-specs">→ 逐项核对参数、证据等级与来源</a>
     <a href="#fp-publication">→ 阅读专业出版稿与深入分析</a>
     <a href="#fp-evidence">→ 直达原始证据与官方文件</a>
   </div>
  </div>
  <aside class="fp-hero-media">{_g_visual(data, name)}
  </aside>
 </div>
</div>
'''
    ident_rows = [
        ("中文产品名", title), ("英文名称", title_en or "—"), ("制造商", company_raw or "—"),
        ("产品类别", category), ("型号 / 系列", _g_model_text(ident)), ("品牌", ident.get("brand") or "—"),
        ("UDI-DI", ident.get("udi_di") or _clean(ident.get("udi_dis") or "") or "—"),
        ("产品代码", ident.get("product_code") or "—"),
        ("监管编号", _clean(ident.get("k_numbers") or ident.get("k_number") or ident.get("pma") or "—")),
        ("数据核验日期", verified or "—"),
    ]
    idgrid = "".join(f'<div><dt>{_e(k)}</dt><dd>{_e(v)}</dd></div>' for k, v in ident_rows)
    overview = f'<p>{_e(exec_summary or "—")}</p><dl class="fp-id" style="margin-top:14px">{idgrid}</dl>'
    if data.get("device_description"):
        overview += f'<p class="fp-note">{_e(_clean(data.get("device_description")))}</p>'

    spec_rows = []
    for p in kp:
        pname = str(p.get("parameter") or "")
        cond = _public_condition_text(_clean(p.get("condition") or p.get("applicable_conditions") or ""))
        model = _clean(p.get("applicable_model") or p.get("applies_to") or "—")
        ev_cell = _evidence_cell(p, data, pname)
        spec_rows.append([
            "<b>" + _e(pname or "—") + "</b>",
            _e(_clean(p.get("value") or "—")),
            _e(model) + (f'<br><span class="fp-small">{_e(cond)}</span>' if cond else ""),
            ev_cell,
        ])
    if spec_rows:
        specs_html = _param_table_html(["参数", "公开值", "适用型号 / 条件", "原始依据"], spec_rows)
    elif isinstance(data.get("specifications"), dict) and data.get("specifications"):
        rows = [[("参数", "<b>" + _e(k) + "</b>"), ("公开值", _e(_clean(v)))] for k, v in data.get("specifications", {}).items()]
        specs_html = _param_table_html(["参数", "公开值"], [[c for _, c in r] for r in rows])
    else:
        specs_html = '<p class="fp-muted">当前技术档案未提供可公开的关键参数表；详见下方边界与专业出版稿。</p>'
    specs_html += '<p class="fp-note">每行主链接一键直达原始来源；页码/表号/图号来自已核实数据；其余来源、证据等级、原文摘录与登记编号在「更多依据与说明」。未公开参数不以推测补齐。</p>'

    intro = pkg.get("technical_intro_zh")
    if isinstance(intro, list):
        intro_html = "".join(f"<p>{_e(x)}</p>" for x in intro if str(x).strip())
    elif isinstance(intro, str):
        intro_html = f"<p>{_e(intro)}</p>"
    else:
        intro_html = ""
    if not intro_html and data.get("device_description"):
        intro_html = f"<p>{_e(_clean(data.get('device_description')))}</p>"
    if not intro_html:
        intro_html = '<p class="fp-muted">工作原理未在公开资料中完整披露；见下方证据边界。</p>'

    comps = [c for c in (pkg.get("components") or []) if isinstance(c, dict)]
    if comps:
        comp_rows = [[_e(c.get("component") or "—"), _e(_clean(c.get("role") or c.get("description") or "—")),
                      _g_ref(c.get("source_ids") or c.get("sources"), data),
                      _e(c.get("grade") or c.get("evidence_grade") or "—")] for c in comps]
        comp_html = _g_table(["部件 / 模块", "作用与说明", "来源", "等级"], comp_rows)
    else:
        sc = data.get("system_components") or []
        if isinstance(sc, list) and sc:
            comp_html = '<ul class="fp-unknowns">' + "".join("<li>" + _e(_clean(x)) + "</li>" for x in sc) + "</ul>"
        else:
            comp_html = '<p class="fp-muted">核心部件清单未公开或未完成核验。</p>'

    reg_rows = []
    k_numbers = ident.get("k_numbers") or (data.get("regulatory") or {}).get("k_numbers") or []
    if k_numbers:
        reg_rows.append(["FDA 510(k) 记录", _e(_clean(k_numbers))])
    if ident.get("pma") or (data.get("regulatory") or {}).get("pma"):
        reg_rows.append(["FDA PMA", _e(ident.get("pma") or (data.get("regulatory") or {}).get("pma"))])
    if ident.get("product_code"):
        reg_rows.append(["产品代码", _e(ident.get("product_code"))])
    if ident.get("k210906_regulation"):
        reg_rows.append(["监管分类", _e(ident.get("k210906_regulation"))])
    if (data.get("regulatory") or {}).get("regulation"):
        reg_rows.append(["监管路径", _e((data.get("regulatory") or {}).get("regulation"))])
    reg_html = _g_table(["监管身份 / 路径", "内容"], reg_rows) if reg_rows else '<p class="fp-muted">监管身份字段待补。</p>'
    eng = [e for e in (pkg.get("engineering_verification") or []) if isinstance(e, dict)]
    if eng:
        eng_rows = []
        for e in eng:
            doc = e.get("doc") or e.get("document") or e.get("reference") or "—"
            pg = e.get("page") or e.get("pages") or ""
            eng_rows.append([
                _e(e.get("test") or e.get("name") or "—"),
                _e(_clean(e.get("acceptance") or e.get("criteria") or "—")),
                _e(_clean(e.get("result") or "—")) + f'<br><span class="fp-small">文件 {_e(doc)}' + (f' · 页码 {_e(pg)}' if pg else '') + '</span>',
                _e(e.get("grade") or e.get("evidence_grade") or "—"),
            ])
        eng_html = _g_table(["验证 / 测试", "验收标准 / 方法", "结果 / 文件", "等级"], eng_rows)
    else:
        eng_html = '<p class="fp-muted">未取得公开工程验证表单；不编造 bench 数据。</p>'
    fda_docs = pkg.get("fda_and_safety_documents") or pkg.get("fda_documents") or []
    docs_html = ""
    if isinstance(fda_docs, list) and fda_docs:
        li = []
        for d in fda_docs:
            if isinstance(d, dict):
                t = d.get("title") or d.get("name") or d.get("doc") or d.get("document") or "文件"
                u = d.get("url") or d.get("link") or ""
                extra = _clean({k: v for k, v in d.items() if k not in ("title", "name", "doc", "document", "url", "link")})[:240]
                if u.startswith("http"):
                    li.append('<li><a href="' + _e(u) + '" target="_blank" rel="noopener noreferrer">' + _e(t) + ' ↗</a>' + (f'：{_e(extra)}' if extra else '') + '</li>')
                else:
                    li.append('<li>' + _e(t) + (f'：{_e(extra)}' if extra else '') + '</li>')
        if li:
            docs_html = '<h3>FDA / 安全文件</h3><ul class="fp-unknowns">' + "".join(li) + "</ul>"

    ce = pkg.get("clinical_evidence")
    clin_html = _render_nested(ce) if ce else '<p class="fp-muted">技术档案未包含临床证据字段；不以其他型号研究外推。</p>'

    pm = data.get("postmarket") or {}
    recalls = [r for r in (data.get("recalls") or []) if isinstance(r, dict)]
    recall_html = ""
    if recalls:
        rl = []
        for r in recalls:
            rl.append("<li><b>" + _e(r.get("number") or "召回") + "</b>：" + _e(_clean(r.get("reason") or r.get("description") or "—")) +
                      f'<br><span class="fp-small">根因：{_e(_clean(r.get("root_cause") or "—"))} · 状态：{_e(r.get("status") or "—")} · 发起：{_e(r.get("initiated") or "—")} · 公示：{_e(r.get("posted") or r.get("date") or "—")}</span>' + "</li>")
        recall_html = '<h3>召回记录</h3><ul class="fp-unknowns">' + "".join(rl) + "</ul>"
    else:
        recall_html = '<p class="fp-muted">未在本次资料中检索到该产品的召回记录；零记录不等于不存在风险。</p>'
    maude = pm.get("maude") if isinstance(pm, dict) else None
    if not maude and isinstance(data.get("postmarket_maude"), dict):
        maude = data.get("postmarket_maude")
    maude_html = ""
    if isinstance(maude, dict):
        total = maude.get("total") or maude.get("total_at_query") or "—"
        et = maude.get("event_type") or {}
        evtxt = " · ".join(f"{_e(k)}：{_e(v)}" for k, v in et.items()) if isinstance(et, dict) else "—"
        caveat = maude.get("caveat") or "报告数为品牌级检索，不是发生率；未做因果裁定。"
        maude_html = f'<h3>MAUDE / 上市后数据边界</h3><p>报告总数：<b>{_e(total)}</b>；事件类型：{evtxt}</p><p class="fp-small">{_e(caveat)}</p>'
    post_html = recall_html + maude_html

    pubs = pkg.get("publications"); pats = pkg.get("patents")
    pubs_html = _render_nested(pubs) if pubs else '<p class="fp-muted">未提供论文/专利汇总。</p>'
    pats_html = _render_nested(pats) if pats else ""
    research_refs = ('<h3>专利与公开文献</h3>' + pats_html) if pats_html else ""
    comp_cmp = pkg.get("competitor_comparison")
    cmp_html = _render_nested(comp_cmp) if comp_cmp else ""

    rd_cards = []
    for q in (pkg.get("rd_questions") or []):
        if not isinstance(q, dict):
            continue
        qa = "".join([
            f'<h3>{_e(q.get("question") or "研发问题")}</h3>',
            f'<p><b>核心发现</b>：{_e(q.get("core_finding") or q.get("finding") or "—")}</p>',
            (f'<p><b>推理与依据</b>：{_e(q.get("reasoning") or "—")}</p>' if q.get("reasoning") else ""),
            (f'<p><b>研发启示</b>：{_e(q.get("rd_implication") or "—")}</p>' if q.get("rd_implication") else ""),
            (f'<p class="fp-small"><b>局限</b>：{_e(q.get("limitations") or "—")}</p>' if q.get("limitations") else ""),
            (f'<p class="fp-small">证据：{_e(_clean(q.get("evidence") or ""))} · 来源：{_g_ref(q.get("source_ids"), data)}</p>' if (q.get("evidence") or q.get("source_ids")) else ""),
        ])
        rd_cards.append('<div class="fp-card">' + qa + '</div>')
    rd_html = ('<div class="fp-grid">' + "".join(rd_cards) + '</div>') if rd_cards else '<p class="fp-muted">暂无结构化研发问题。</p>'
    unk = pkg.get("unknowns") or []
    bnd = pkg.get("boundaries") or []
    cnf = pkg.get("conflicts") or []
    def _g_list(v):
        if isinstance(v, list):
            return '<ul class="fp-unknowns">' + "".join("<li>" + _e(_clean(x)) + "</li>" for x in v) + "</ul>"
        if isinstance(v, dict):
            return _render_nested(v)
        return f"<p>{_e(_clean(v))}</p>" if v else ""
    unk_html = '<div class="fp-grid"><div class="fp-card"><h3>未公开 / 待核实</h3>' + (_g_list(unk) or '<p class="fp-muted">—</p>') + '</div><div class="fp-card"><h3>证据边界</h3>' + (_g_list(bnd) or '<p class="fp-muted">—</p>') + (('<h3>争议 / 冲突</h3>' + _g_list(cnf)) if cnf else '') + '</div></div>'

    md = _pub_md(name)
    pub_html = _md_to_html(md)

    ev_items = []
    for s in sources:
        sid = str(s.get("id") or "")
        url = str(s.get("url") or "")
        title_s = s.get("title") or s.get("name") or sid
        grade = str(s.get("evidence_grade") or s.get("grade") or "—")
        gcls = "fp-grade--" + ("a" if grade.lower().startswith("a") else "b" if grade.lower().startswith("b") else "c" if grade.lower().startswith("c") else "unknown")
        pubname = s.get("publisher") or ""
        note = s.get("note") or s.get("supports") or ""
        if url.startswith(("http://", "https://")):
            link = f'<a class="fp-orig" href="{_e(url)}" target="_blank" rel="noopener noreferrer">打开原文 ↗</a>'
            url_show = f'<a href="{_e(url)}" target="_blank" rel="noopener noreferrer">{_e(url)}</a>'
        else:
            link = ''
            url_show = '<span class="fp-muted">内部数据库（非公开，不提供外链）</span>'
        ev_items.append(
            f'<details class="fp-src-item" id="src-{_e(sid)}"><summary><span class="fp-src-id">{_e(sid)}</span>'
            f'<span class="fp-src-title">{_e(title_s)}</span><span class="fp-grade {gcls}">证据 {_e(grade.upper())}</span>'
            f'<span class="fp-src-meta">{_e(pubname)}</span></summary><div class="fp-src-body">'
            f'<p><b>说明 / 中文摘要</b>：{_e(note or "—")}</p><p>{link}</p>'
            f'<p class="fp-small">原始链接：<span class="fp-url">{url_show}</span></p></div></details>'
        )
    ev_html = '<p class="fp-small">共 ' + str(len(sources)) + ' 条来源；点击展开查看说明与原始链接。内部数据库来源不对外跳转。</p><div class="fp-src-list">' + "".join(ev_items) + '</div>'

    sections = [
        ("fp-overview", "01 · 产品概览", "产品定位、型号与核心结论", "产品概览", overview),
        ("fp-specs", "02 · 核心参数", "核心参数与原始依据", "核心参数", specs_html),
        ("fp-components", "03 · 产品结构", "核心部件与技术结构", "产品结构", comp_html),
        ("fp-principle", "04 · 技术原理", "工作原理与核心技术", "技术原理", intro_html),
        ("fp-clinical", "05 · 临床证据", "临床证据与研究边界", "临床证据", clin_html),
        ("fp-regulatory", "06 · 监管与安全", "监管身份、路径与工程验证", "监管与安全", reg_html + '<h3>工程验证</h3>' + eng_html + docs_html),
        ("fp-safety", "07 · 上市后安全", "上市后安全、召回与 MAUDE 数据", "上市后安全", post_html),
        ("fp-papers", "08 · 相关论文", "相关论文与关联等级", "相关论文", _paper_assoc_block(name) + pubs_html),
        ("fp-patents", "09 · 专利技术", "专利与公开文献线索", "专利技术", research_refs or '<p class="fp-muted">暂无专利线索。</p>'),
        ("fp-competitors", "10 · 竞品对比", "竞争产品与技术路线", "竞品对比", cmp_html or '<p class="fp-muted">暂无竞品对比。</p>'),
        ("fp-research", "11 · 研发分析", "研发问题、未公开边界与下一步", "研发分析", '<h3>工程师应该先问的研发问题</h3>' + rd_html),
        ("fp-unknowns", "12 · 未公开信息", "未公开 / 待核实与证据边界", "未公开信息", unk_html),
        ("fp-page-loc", "13 · 页级证据", "关键页级证据定位（PDF 物理页）", "页级证据定位", _g_page_locators(pkg)),
        ("fp-publication", "14 · 专业出版稿", "完整中文专业出版稿", "专业出版稿", pub_html),
        ("fp-evidence", "15 · 原始文件", "原始证据中心与官方来源", "原始文件", ev_html),
    ]
    sidebar = "".join(f'<a href="#{sid}">{_e(label)}</a>' for sid, _, _, label, _ in sections)
    toc = f'<aside class="fp-side" aria-label="本页目录"><b>本页目录</b>{sidebar}</aside>'
    body_parts = [_g_section(sid, kicker, heading, inner) for sid, kicker, heading, _, inner in sections]
    body_sections = ('<div class="fp-main" id="fp-main">' + "".join(body_parts)
                    + _related_flagships_html(name, category) + '</div>')
    content = (hero + f'<div class="fp-mobile-toc"><details><summary>本页目录 / 章节</summary>{sidebar}</details></div>'
               + '<div class="fp-layout">' + toc + body_sections + '</div>'
               + '<button type="button" id="fp-back-top" class="fp-back-top" aria-label="返回页面顶部">↑ 顶部</button>')
    content += '<script>document.addEventListener("DOMContentLoaded",function(){var b=document.getElementById("fp-back-top");if(!b)return;function t(){b.classList.toggle("show",window.scrollY>500)}window.addEventListener("scroll",t,{passive:true});t();b.addEventListener("click",function(){window.scrollTo({top:0,behavior:"smooth"})});});</script>'
    content += '<script>(function(){var root=document.querySelector(".fp");if(!root)return;var btns=Array.prototype.slice.call(root.querySelectorAll("[data-gdepth]"));var secs=Array.prototype.slice.call(root.querySelectorAll(".fp-section"));var core=["fp-overview","fp-specs","fp-components","fp-principle","fp-clinical","fp-regulatory","fp-safety","fp-evidence"];function set(mode){btns.forEach(function(b){b.setAttribute("aria-pressed",b.getAttribute("data-gdepth")===mode?"true":"false");});secs.forEach(function(s){s.hidden=(mode!=="all"&&core.indexOf(s.id)<0);});root.querySelectorAll(".fp-side a,.fp-mobile-toc a").forEach(function(a){var t=document.getElementById((a.getAttribute("href")||"").slice(1));a.hidden=t?!!t.hidden:false;});}btns.forEach(function(b){b.addEventListener("click",function(){set(b.getAttribute("data-gdepth"));var u=new URL(location.href);u.searchParams.set("mode",b.getAttribute("data-gdepth"));history.replaceState(null,"",u);});});var m=new URLSearchParams(location.search).get("mode");set(m==="all"?"all":"brief");root.querySelectorAll("a[href^=\\"#\\"]").forEach(function(a){a.addEventListener("click",function(){var h=a.getAttribute("href")||"";var t=document.getElementById(h.slice(1));if(t&&t.classList&&t.classList.contains("fp-section")&&t.hidden){set("all");}});});})();</script>'
    desc = _g_clip(exec_summary or (title + "：" + title_en), 150)
    share_meta = (f'<meta name="description" content="{_e(desc)}">'
                  f'<meta property="og:title" content="{_e(title)} · 旗舰技术档案 · MedRadar">'
                  f'<meta property="og:description" content="{_e(desc)}"><meta property="og:type" content="article">'
                  f'<meta name="twitter:card" content="summary"><link rel="canonical" href="https://medradar.icu/flagship/{_e(slug)}">')
    _mr_follow = ""
    _mr_script = ""
    try:
        from . import my_radar as _my_radar
        _mr_follow = _my_radar.product_follow_html(text=" ".join(str(data.get(k) or "") for k in ("title_zh", "title_en", "product_id", "slug", "title")))
        _mr_script = _my_radar.PRODUCT_FOLLOW_SCRIPT if _mr_follow else ""
    except Exception:
        pass
    content = _mr_follow + content
    return _public_telemetry_html(layout(title=title + " · " + status_label + " · MedRadar", body=content, active="flagship",
                  meta='<meta name="medradar-page" content="flagship-product">' + share_meta,
                  scripts=_mr_script))


def product_html(data) -> str:
    from .pages import layout
    ident=_identity(data)
    title = data.get("title_zh") or data.get("title_en") or "旗舰技术档案"
    is_fara = str(data.get("product_id", "")).endswith("01")
    if is_fara:
        hero = f'''<style>{PAGE_CSS}</style><div class="fp">
<div class="fp-hero fp-hero--product">
<nav class="fp-crumb" aria-label="面包屑"><a href="/flagship">旗舰技术档案</a> <span aria-hidden="true">/</span> <span>FARAWAVE 1.0 31 mm</span></nav>
 <div class="fp-hero-grid">
  <div class="fp-hero-copy">
   <div class="fp-eyebrow">MedRadar Intelligence · 旗舰技术档案</div>
   <p class="fp-hero-company">波士顿科学 · Boston Scientific</p>
   <h1>{_e(title)}</h1>
   <p class="fp-sub">{_e(data.get("title_en") or "")}</p>
   <p class="fp-small" style="margin:4px 0 0">证据截止 {_e(str(data.get("generated_at") or "2026-12-19")[:10])} · {len(data.get("sources") or [])} 条原始来源（A 级 {sum(1 for _s in (data.get("sources") or []) if str(_s.get("evidence_grade") or _s.get("grade") or "").lower().startswith("a"))} · B 级 {sum(1 for _s in (data.get("sources") or []) if str(_s.get("evidence_grade") or _s.get("grade") or "").lower().startswith("b"))} · C 级 {sum(1 for _s in (data.get("sources") or []) if str(_s.get("evidence_grade") or _s.get("grade") or "").lower().startswith("c"))}） · 每条来源附中文摘要与原文链接 · 中文为辅助翻译 · <a href="{_e(next((_s.get("url") for _s in (data.get("sources") or []) if _s.get("id")=="S01"), ""))}" target="_blank" rel="noopener noreferrer">官方产品页 ↗</a></p>
   <p class="fp-hero-one">用于药物难治性、复发性、症状性阵发性心房颤动肺静脉隔离的脉冲电场消融（Pulsed Field Ablation，PFA）导管；31 mm 目标型号。</p>
   <div class="fp-keygrid">
    <div class="fp-stat"><b>31 mm</b><span>完全展开远端直径（目标型号）</span>{_fara_ev(data,"完全展开远端直径","完全展开远端直径")}</div>
    <div class="fp-stat"><b>12F（约 4.0 mm）</b><span>导管轴外径</span>{_fara_ev(data,"导管轴外径","导管轴外径")}</div>
    <div class="fp-stat"><b>5 瓣 · 20 电极</b><span>每瓣 4 个电极</span>{_fara_ev(data,"电极数","电极数")}</div>
    <div class="fp-stat"><b>115 cm</b><span>有效工作长度</span>{_fara_ev(data,"可用长度","可用长度")}</div>
    <div class="fp-stat"><b>篮状 / 花瓣状</b><span>两种公开展开形态</span>{_fara_ev(data,"部署形态","部署形态")}</div>
    <div class="fp-stat"><b>脉冲电场消融</b><span>不可逆电穿孔（IRE）技术路线</span>{_fara_ev(data,"型号/REF","脉冲电场消融")}</div>
   </div>
   <div class="fp-actions"><a class="fp-btn" href="#fp-specs">查看技术参数</a><a class="fp-btn fp-btn--ghost" href="#fp-visual">查看产品结构</a><a class="fp-btn fp-btn--ghost" href="#fp-premarket">工程验证</a><a class="fp-btn fp-btn--ghost" href="#fp-postmarket">重点风险</a><a class="fp-btn fp-btn--ghost" href="#fp-origdocs">原始资料</a><a class="fp-btn" href="/flagship/farawave-31mm/report.pdf">下载中文研究报告 ↓</a><button type="button" class="fp-btn fp-btn--ghost" onclick="var a=document.querySelector('[data-depth=all]'); if(a){{a.click();}} setTimeout(function(){{window.print();}},60);">打印本页</button></div>
   <div class="fp-findings"><b>最值得先看的五个发现</b>
    <a href="#fp-specs">→ 同一目标导管具有两种公开展开形态：篮状（basket）与花瓣状（flower）</a>
    <a href="#fp-specs">→ 五瓣式远端结构共布置 20 个电极，每瓣 4 个</a>
    <a href="#fp-premarket">→ 公开 FDA 审评资料包含多类导管工程与台架验证</a>
    <a href="#fp-postmarket">→ 部分批次曾涉及远端电极环相关召回 Z-2278-2025</a>
    <a href="#fp-trials">→ 原始 PAF 批准与后续持续性 AF 标签扩展具有不同证据基础</a>
   </div>
   <div class="fp-mode" role="group" aria-label="阅读深度"><span>阅读深度</span><button type="button" data-depth="brief" aria-pressed="false">30 秒概览</button><button type="button" data-depth="study" aria-pressed="false">5 分钟研究</button><button type="button" data-depth="all" aria-pressed="true">20 分钟深度</button></div>
  </div>
  <aside class="fp-hero-media">
   <figure class="fp-photo"><img id="fp-hero-img" src="/flagship/assets/farawave-31mm-flower.jpg" alt="Boston Scientific FARAWAVE 31 mm 官方产品图：flower 形态" width="1302" height="1302" loading="eager" fetchpriority="high" decoding="async"><figcaption>官方产品图：FARAWAVE 31 mm，可切换 flower 与 basket 形态。来源：Boston Scientific 官方产品页，原图未修改。</figcaption></figure>
   <div class="fp-hero-thumbs" role="group" aria-label="切换官方产品图"><button type="button" class="fp-orig" data-heroimg="/flagship/assets/farawave-31mm-flower.jpg" data-heroalt="Boston Scientific FARAWAVE 31 mm 官方产品图：flower 形态" aria-pressed="true">flower 形态</button><button type="button" class="fp-orig" data-heroimg="/flagship/assets/farawave-31mm-basket-angle.jpg" data-heroalt="Boston Scientific FARAWAVE 31 mm 官方产品图：basket/flower 形态与导丝" aria-pressed="false">basket 形态与导丝</button></div>
  </aside>
 </div>
</div>
'''
    else:
        hero = f'''<style>{PAGE_CSS}</style><div class="fp">
<div class="fp-hero">
  <div class="fp-eyebrow">MedRadar Intelligence · 旗舰技术档案</div>
  <h1>{_e(title)}</h1>
  <p class="fp-sub">{_e(data.get("title_en") or "")}</p>
  <div class="fp-chips">{_id_links(data, ident)}</div>
  <div class="fp-actions"><a class="fp-btn" href="#fp-evidence">查看原始证据中心 →</a><a class="fp-btn fp-btn--ghost" href="/flagship">全部旗舰技术档案</a><a class="fp-btn fp-btn--ghost" href="#fp-specs">参数与来源</a><button class="fp-btn fp-btn--ghost" type="button" onclick="window.print()">打印 / 另存为 PDF</button></div>
  <div class="fp-mode" role="group" aria-label="阅读深度"><span>阅读深度</span><button type="button" data-depth="brief" aria-pressed="false">30 秒概览</button><button type="button" data-depth="study" aria-pressed="false">5 分钟研究</button><button type="button" data-depth="all" aria-pressed="true">20 分钟深度</button></div>
</div>
'''
    from . import my_radar as _my_radar
    _mr_follow = _my_radar.product_follow_html(text=" ".join(str(data.get(k) or "") for k in ("title_zh", "title_en", "product_id", "slug", "title")))
    body = _mr_follow + hero + f'''{_sections(data)}
</div>
{PRODUCT_JS}'''

    is_fara = str(data.get("product_id", "")).endswith("01")
    desc = "波士顿科学 FARAWAVE 1.0 31 mm 脉冲电场消融导管：31 mm、12F、5 瓣 20 电极、115 cm；含中文工程参数、ADVENT/ADVANTAGE AF 临床证据、召回 Z-2278-2025、竞品对比与 29 条原始来源直达。" if is_fara else (str(data.get("title_zh") or data.get("title_en") or "") + "：MedRadar 旗舰技术档案，中文结构化参数与原始证据。")
    share_meta = f'<meta name="description" content="{_e(desc)}"><meta property="og:title" content="{_e(title)} · 旗舰技术档案 · MedRadar"><meta property="og:description" content="{_e(desc)}"><meta property="og:type" content="article"><meta name="twitter:card" content="summary">'
    if is_fara:
        share_meta += '<meta property="og:image" content="https://medradar.icu/flagship/assets/farawave-31mm-flower.jpg"><meta property="og:image:alt" content="Boston Scientific FARAWAVE 31 mm 官方产品图（flower 形态）"><meta property="og:url" content="https://medradar.icu/flagship/farawave-31mm"><link rel="canonical" href="https://medradar.icu/flagship/farawave-31mm">'
    if is_fara:
        _faq_pairs=[
            ("这是什么产品？","波士顿科学 FARAWAVE 1.0 31 mm 脉冲电场消融（PFA）导管，5 条 spline / 20 个电极，需配合 FARASTAR 发生器、连接电缆与 FARADRIVE 可调弯鞘；原始适应证为阵发性 AF 的肺静脉隔离，依据 PMA P230030 与 ADVENT 系统级研究。证据：S04、S05、S06、S08。"),
            ("31 mm、35 mm 和 FARAWAVE NAV 有什么区别？","本页目标为 31 mm，REF M004PF41M401、UDI-DI 00191506043148；35 mm 是另一型号（REF M004PF41M402）；FARAWAVE NAV 是后续/平行系统家族成员，不等同于本型号。三者不能混用参数、临床或召回数据。"),
            ("ADVENT 和 ADVANTAGE AF 有什么不同？","ADVENT 是 PAF 随机对照非劣效研究（FARAPULSE 系统 vs 热消融），是系统级证据；ADVANTAGE AF Phase 1 是持续性 AF 标签扩展（P230030/S007）支持性单臂研究，不能替代随机对照。"),
            ("召回 Z-2278-2025 是什么问题？","部分受影响批次的导管远端电极环可能因特定制造设备产生裂纹；公开根因类别为不合格材料/组件，措施为紧急医疗器械移除与退回。召回记录未给出发生率或现场失效率。"),
            ("证据等级如何阅读？","A 级 = 监管原件/官方注册数据/原始说明书或审评文件；B 级 = 同行评审论文、结构化二次研究或候选专利线索；C 级 = 厂商公开资料；待核验 = 尚未取得原始文件或完成交叉核对。全部 29 条来源可直接跳转原文。"),
            ("页面上的中文是官方译本吗？","不是。中文为 MedRadar 辅助翻译与中文知识整理，不是 FDA 或制造商官方中文译本；原始英文标题、数值、链接与原始文件全部保留，决策时以原始文件为准。")
        ]
        _faq_ld={"@context":"https://schema.org","@type":"FAQPage","mainEntity":[{"@type":"Question","name":q,"acceptedAnswer":{"@type":"Answer","text":a}} for q,a in _faq_pairs]}
        _dev_ld={"@context":"https://schema.org","@type":"MedicalDevice","name":"Boston Scientific FARAWAVE 1.0 Pulsed Field Ablation Catheter, 31 mm","alternateName":"FARAWAVE 1.0 31 mm 脉冲电场消融导管","manufacturer":{"@type":"Organization","name":"Boston Scientific"},"model":"M004PF41M401","identifier":"00191506043148","url":"https://medradar.icu/flagship/farawave-31mm","image":"https://medradar.icu/flagship/assets/farawave-31mm-flower.jpg","description":"31 mm、12F、5瓣20电极、115cm；ADVENT/ADVANTAGE AF 证据与 29 条原始来源中文研发情报档案。"}
        for _ld in (_faq_ld,_dev_ld):
            share_meta += '<script type="application/ld+json">' + json.dumps(_ld, ensure_ascii=False).replace("</", "<\\/") + '</script>'
    preload = '<link rel="preload" as="image" href="/flagship/assets/farawave-31mm-flower.jpg" fetchpriority="high">' if is_fara else ''
    body += '<button type="button" id="fp-back-top" class="fp-back-top" aria-label="返回页面顶部">↑ 顶部</button>'
    return _public_telemetry_html(layout(title=str(title) + " · 旗舰技术档案 · MedRadar", body=body, active="flagship", meta='<meta name="medradar-page" content="flagship-product">' + share_meta + preload, scripts=(_my_radar.PRODUCT_FOLLOW_SCRIPT if _mr_follow else "")))

def index_html(q: str = "", cat: str = "", page: int = 0, sort: str = "") -> str:
    from .pages import layout
    rows = _portfolio()
    focus = (q or "").strip()
    cat = (cat or "").strip()
    sort = (sort or "").strip()
    if sort not in ("", "photo", "sources", "recent", "name"):
        sort = ""
    focus_l = focus.lower()
    focusbox = ""
    if focus and ("farawave" in focus_l or focus_l in ("m004pf41m401", "00191506043148")):
        focusbox = '<div class="fp-focusbox"><b>FARAWAVE 型号辨识</b>：旗舰档案目标为 <b>FARAWAVE 1.0 31 mm</b>（REF <b>M004PF41M401</b>，UDI-DI <b>00191506043148</b>）。同家族的 35 mm（REF M004PF41M402）为另一型号，需单独核对；FARAWAVE NAV 是系统家族成员，不等同于本型号。 <a href="/flagship/farawave-31mm">进入 31 mm 完整技术档案 →</a></div>'
    metas = []
    for idx, r in enumerate(rows):
        fid = str(r.get("file") or "")
        slug = SLUGS.get(fid, "")
        data = _load(fid) or {}
        pkg = _pkg(fid) or {}
        ident = _identity(data) if isinstance(data, dict) else {}
        if not ident and isinstance(pkg.get("identity"), dict):
            ident = pkg.get("identity") or {}
        company = _company_label(_company(data) if isinstance(data, dict) and _company(data) != "—" else ident.get("manufacturer"))
        category = category_for(fid, ident)
        title = str(r.get("title_zh") or data.get("title_zh") or pkg.get("title_zh") or r.get("title") or fid)
        title_en = str(data.get("title_en") or pkg.get("title_en") or "")
        hay = " ".join([title, title_en, fid, slug, company, category, _g_model_text(ident), _clean(ident.get("udi_di") or ident.get("udi_dis") or ""), _clean(ident.get("k_numbers") or ident.get("k_number") or ident.get("pma") or ""), str(pkg.get("executive_summary_zh") or "")]).lower()
        hay = (hay + " " + _company_alias_text(title, title_en, company, category)).lower()
        n_src = len(data.get("sources") or []) if isinstance(data, dict) else int(r.get("sources") or 0)
        date_txt = str(pkg.get("generated_at") or data.get("generated_at") or "")[:10]
        has_photo = bool(_fleet_media_visual(slug)) or fid in _OFFICIAL_CARD_IMAGES or fid == "FARAWAVE-01" or slug in _VERIFIED_OFFICIAL_IMAGES
        metas.append({"row": r, "idx": idx, "fid": fid, "category": category, "hay": hay, "sources": n_src,
                      "date": date_txt, "photo": has_photo, "title": title})
    pub_n = sum(1 for r in rows if _is_published_fid(str(r.get("file") or "")))
    focus_pool = [m for m in metas if (not focus_l) or focus_l in m["hay"]]
    counts: dict[str, int] = {}
    for m in focus_pool:
        counts[m["category"]] = counts.get(m["category"], 0) + 1
    pool = focus_pool
    if cat and cat not in ("全部", "all"):
        pool = [m for m in pool if m["category"] == cat]
    if sort == "photo":
        pool = sorted(pool, key=lambda m: (0 if m["photo"] else 1, m["idx"]))
    elif sort == "sources":
        pool = sorted(pool, key=lambda m: (-m["sources"], m["idx"]))
    elif sort == "recent":
        pool = sorted(pool, key=lambda m: (m["date"], -m["idx"]), reverse=True)
    elif sort == "name":
        pool = sorted(pool, key=lambda m: (m["title"].casefold(), m["idx"]))
    matched = len(pool)
    per_page = 24
    total_pages = max(1, (matched + per_page - 1) // per_page)
    cur_page = 0
    if page and int(page) > 0:
        cur_page = min(max(int(page), 1), total_pages)
        pool = pool[(cur_page - 1) * per_page: cur_page * per_page]
    cards = _index_cards([m["row"] for m in pool], "", "")
    chip_order = ["全部"] + list(_CATEGORY_ORDER)
    derived = [c for c in sorted(counts, key=lambda k: (-counts[k], k)) if c not in chip_order]
    chip_order += derived
    chips = []
    for c in chip_order:
        if c == "全部":
            n = len(focus_pool)
            active = not cat
            href = _flag_qs(focus, "", sort)
        else:
            n = counts.get(c, 0)
            if n <= 0 and c != cat:
                continue
            active = c == cat
            href = _flag_qs(focus, c, sort)
        chips.append('<a class="fp-chip' + (' fp-chip--accent' if active else '') + '" href="' + _e(href) + '">' + _e(c) + ' <b>' + str(n) + '</b></a>')
    catbar = '<div class="fp-chips" role="group" aria-label="按医疗器械领域筛选" style="margin:14px 0 0">' + "".join(chips) + '</div>'
    sort_labels = [("", "默认顺序"), ("photo", "有官方图优先"), ("sources", "来源最多"), ("recent", "最新核验"), ("name", "名称")]
    sortbar = ('<div class="fp-chips" role="group" aria-label="排序" style="margin:10px 0 0"><span class="fp-small" style="align-self:center">排序：</span>'
               + "".join('<a class="fp-chip' + (' fp-chip--accent' if sort == k else '') + '" href="' + _e(_flag_qs(focus, cat, k)) + '">' + _e(lbl) + '</a>' for k, lbl in sort_labels)
               + '</div>')
    pager = _flag_pager(cur_page, total_pages, focus, cat, sort) if cur_page else ""
    count_txt = '共 <b>' + str(len(rows)) + '</b> 份档案 · 已公开 <b>' + str(pub_n) + '</b> 份 · 当前匹配 <b>' + str(matched) + '</b> 份'
    if cur_page:
        count_txt += ' · 第 ' + str(cur_page) + ' / ' + str(total_pages) + ' 页'
    body = f'''<style>{PAGE_CSS}
#factory-verified{{scroll-margin-top:84px}}
.fp-pager{{margin-top:18px}}
</style><div class="fp">
<div class="fp-index-head">
  <div class="fp-eyebrow">MedRadar Intelligence · 旗舰技术档案</div>
  <h1>旗舰技术档案</h1>
  <p class="fp-sub">围绕具体高端医疗器械，把监管身份、参数、工作原理、临床与上市后证据、专利、未公开边界和研发判断连成一条可追溯的证据链。已公开 <b>{pub_n}</b> 份技术档案：完整技术档案与已核实基础档案分别标注，未完成核验的内容明确写为待核实。</p>
  <form class="fp-index-search" method="get" action="/flagship" role="search">{('<input type="hidden" name="cat" value="'+_e(cat)+'">' if cat else '')}{('<input type="hidden" name="sort" value="'+_e(sort)+'">' if sort else '')}<input type="search" name="q" value="{_e(focus)}" placeholder="搜索中文/英文产品名、品牌、型号、UDI 或监管编号" aria-label="搜索旗舰产品"><button type="submit">搜索旗舰档案</button></form>
  {catbar}
  {sortbar}
  <p class="fp-small" style="margin:10px 0 0">{count_txt}</p>
  {pager}
</div>
{focusbox}
<div class="fp-index-grid">{cards}</div>
{pager}
{_factory_verified_index_html()}
<div class="fp-focusbox" style="margin-bottom:28px"><b>阅读边界</b>：完整技术档案与已核实基础档案均只呈现公开来源支持的内容；未公开、未核实、临床证据不足与召回数据边界逐项标注。研究更新中的产品不开放产品页，不用占位内容冒充满分档案。</div>
</div>'''
    return layout(title="旗舰技术档案 · MedRadar Intelligence", body=body, active="flagship", meta='<meta name="medradar-page" content="flagship-index">')

def slug_from_query(text: str) -> str | None:
    t=(text or "").strip().lower()
    if not t: return None
    raw=str(text or "").strip()
    if raw in ("M004PF41M401","00191506043148") or t in ("m004pf41m401","00191506043148"):
        return "farawave-31mm"
    if "farawave" in t or "p230030" in t:
        return "farawave-31mm" if t in ("farawave","farawave 31mm","farawave 31","p230030") else None
    return None

def redirect_for_device_query(query: str) -> str | None:
    q=(query or "").strip()
    if not q: return None
    ql=q.lower()
    if q in ("M004PF41M401","00191506043148") or ql in ("m004pf41m401","00191506043148"):
        return "/flagship/farawave-31mm"
    if "farawave" in ql and not any(x in ql for x in ("432","m402","nav")):
        return "/flagship?q=farawave-31mm"
    # PHASE II (2026-12-23): 型号查询（Evita V800 等）在 UDI 注册库里没有同名登记时曾落到「没有找到」，
    # 而旗舰技术档案里已有该型号。型号来自实体注册表的显式数据，不做猜测。
    try:
        from .entity_registry import match_product
        hits = match_product(q)
        if hits:
            return str(hits[0]["href"])
    except Exception:
        pass
    return None

def register(router: Any) -> None:
    from fastapi import Query
    from fastapi.responses import HTMLResponse, RedirectResponse
    @router.get("/flagship", response_class=HTMLResponse)
    def flagship_index(q: str = Query("", max_length=120), cat: str = Query("", max_length=40),
                       page: int = Query(1, ge=1, le=1000), sort: str = Query("", max_length=16)) -> Any:
        return HTMLResponse(index_html(q=q, cat=cat, page=page, sort=sort))

    @router.get("/flagship/farawave-31mm", response_class=HTMLResponse)
    def farawave_page() -> Any:
        data = _load("FARAWAVE-01")
        if not isinstance(data, dict):
            from .pages import layout
            return HTMLResponse(layout(title="旗舰档案暂不可用 · MedRadar", body='<div class="gap"><b>旗舰档案数据暂时无法读取。</b> 请稍后重试或返回 <a href="/flagship">旗舰技术档案</a>。</div>', active="flagship"), status_code=503)
        return HTMLResponse(product_html(data))

    @router.get("/flagship/assets/cover/{name}.svg")
    def flagship_cover_asset(name: str) -> Any:
        from fastapi import HTTPException
        from fastapi.responses import Response
        if not re.fullmatch(r"[A-Za-z0-9._-]+", name or ""):
            raise HTTPException(status_code=404, detail="cover not found")
        info = _cover_info(name)
        if not info:
            raise HTTPException(status_code=404, detail="cover not found")
        return Response(content=_cover_svg(info), media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})

    @router.get("/flagship/assets/media/{slug}/{filename}")
    def flagship_media_asset(slug: str, filename: str) -> Any:
        from fastapi.responses import FileResponse
        from fastapi import HTTPException
        if not re.fullmatch(r"[A-Za-z0-9._-]+", slug or "") or not re.fullmatch(r"[A-Za-z0-9._-]+", filename or ""):
            raise HTTPException(status_code=404, detail="asset not found")
        # `.` is in the character class above, so `..` passes the regex. Measured 2026-12-22: slug=".." resolved
        # to docs/assets/ASSETS.md and p.is_file() was True. Containment is checked on the resolved path instead.
        root = (Path(__file__).resolve().parents[2] / "docs" / "flagship-fleet").resolve()
        d = (root / slug / "assets").resolve()
        p = (d / filename).resolve()
        if d.parent.parent != root or p.parent != d or not p.is_file():
            raise HTTPException(status_code=404, detail="asset not found")
        media = "image/png" if filename.lower().endswith(".png") else ("image/webp" if filename.lower().endswith(".webp") else "image/jpeg")
        return FileResponse(str(p), media_type=media, headers={"Cache-Control": "public, max-age=86400"})

    @router.get("/flagship/assets/{name}")
    def flagship_asset(name: str) -> Any:
        from fastapi.responses import FileResponse
        from fastapi import HTTPException
        allowed = {
            "farawave-31mm-flower.jpg": "docs/flagship-001/FARAWAVE-01/assets/farawave-31mm-flower.jpg",
            "farawave-31mm-basket-angle.jpg": "docs/flagship-001/FARAWAVE-01/assets/farawave-31mm-basket-angle.jpg",
            "farawave-flower-callout-official.png": "docs/flagship-001/FARAWAVE-01/assets/farawave-flower-callout-official.png",
            "farastar-generator-official.png": "docs/flagship-001/FARAWAVE-01/assets/farastar-generator-official.png",
            "faradrive-sheath-official.jpg": "docs/flagship-001/FARAWAVE-01/assets/faradrive-sheath-official.jpg",
            "intellivue-mx850-official.jpg": "docs/flagship-001/06-INTELLIVUE-MX850/assets/intellivue-mx850-official.jpg",
            "evoque-tout.png": "docs/flagship-001/04-EVOQUE/assets/evoque-tout.png",
            "evoque-system-brochure.jpg": "docs/flagship-001/04-EVOQUE/assets/evoque-system-brochure.jpg",
            "voluson-signature-20-hero.png": "docs/flagship-001/05-VOLUSON-SIGNATURE-20/assets/voluson-signature-20-hero.png",
            "micra-av2-official.png": "docs/flagship-001/02-MICRA-AV2/assets/micra-av2-official.png",
            "hugo-ras-system-numbered.jpg": "docs/flagship-001/08-HUGO-RAS/assets/hugo-ras-system-numbered.jpg",
            "triclip-g4-ssed-figure1.png": "docs/flagship-001/03-TRICLIP-G4/assets/triclip-g4-ssed-figure1.png",
            "masimo-root-manual-cover.png": "docs/flagship-001/10-MASIMO-ROOT/assets/masimo-root-manual-cover.png",
            "evita-v800-official.jpg": "docs/flagship-001/07-EVITA-V800/assets/evita-v800-official.jpg",
            "harmonic-1100-official.jpg": "docs/flagship-001/09-HARMONIC-1100/assets/harmonic-1100-official.jpg",
            "cochlear-osia-3-sound-processor-official.png": "docs/flagship-factory/cochlear-osia-3-i-sound-k260902/assets/cochlear-osia-3-sound-processor-official.png",
            "uangio-aviva-cx-official.png": "docs/flagship-factory/uangio-aviva-cx-k253726/assets/uangio-aviva-cx-official.png",
            "symbia-pro-specta-official.jpg": "docs/flagship-factory/symbia-pro-specta-q3-11364751-k261315/assets/symbia-pro-specta-official.jpg",
            "septalign-product-thumbnail-official.png": "docs/flagship-factory/septalign-spln001-k260620/assets/septalign-product-thumbnail-official.png",
            "northstar-official.jpg": "docs/flagship-factory/northstar-mapping-map01-or-map01-k261119/assets/northstar-official.jpg",
            "access-bnp-nt-probnp-official.jpg": "docs/flagship-factory/access-nt-probnp-k262109/assets/access-bnp-nt-probnp-official.jpg",
            "dynamis-official.png": "docs/flagship-factory/dynamis-robotic-surgical-k260369/assets/dynamis-official.png",
            "acist-pro-official.png": "docs/flagship-factory/acist-pro-diagnostic-019304-processing-k252653/assets/acist-pro-official.png",
            "memo4d-official.png": "docs/flagship-factory/memo-4d-curve-semirigid-mitral-k261707/assets/memo4d-official.png",
            "lg-40ht513d-official.jpg": "docs/flagship-factory/medical-monitor-40ht513d-k261213/assets/lg-40ht513d-official.jpg",
            "mobilelink-official.png": "docs/flagship-factory/mobilelink-acetabular-cup-40mm-id-k261009/assets/mobilelink-official.png",
            "jada-system-official-ifu-diagram.jpg": "docs/flagship-factory/jada-jada-2002-k253642/assets/jada-system-official-ifu-diagram.jpg",
            "millipede-088-official-ifu-schematic.png": "docs/flagship-factory/millipede88-access-catheter-k253901/assets/millipede-088-official-ifu-schematic.png",
        }
        rel = allowed.get(name)
        if not rel:
            raise HTTPException(status_code=404, detail="asset not found")
        p = Path(__file__).resolve().parents[2] / rel
        if not p.is_file():
            raise HTTPException(status_code=404, detail="asset not found")
        return FileResponse(str(p), media_type="image/png" if name.endswith(".png") else "image/jpeg")

    @router.get("/flagship/farawave-31mm/report.pdf")
    def farawave_report_pdf() -> Any:
        from fastapi.responses import FileResponse
        from fastapi import HTTPException
        here = Path(__file__).resolve()
        pdf = here.parents[2] / "docs/flagship-001/FARAWAVE-01/FARAWAVE-31mm-report.pdf"
        if not pdf.is_file():
            raise HTTPException(status_code=404, detail="report not found")
        return FileResponse(str(pdf), media_type="application/pdf", filename="FARAWAVE-31mm-report.pdf")

    @router.get("/flagship/{slug}/report.pdf")
    def flagship_generic_report_pdf(slug: str) -> Any:
        from fastapi.responses import FileResponse
        from fastapi import HTTPException
        if _factory_verified(slug):
            fpdf = Path(__file__).resolve().parents[2] / "docs/flagship-factory" / slug / (slug + "-report.pdf")
            if fpdf.is_file():
                return FileResponse(str(fpdf), media_type="application/pdf", filename=slug + "-report.pdf")
        name = _SLUGS.get(slug)
        if not name:
            raise HTTPException(status_code=404, detail="report not found")
        if name in _FLEET_IDS:
            pdf = Path(__file__).resolve().parents[2] / "docs/flagship-fleet" / name / (slug + "-report.pdf")
        else:
            pdf = Path(__file__).resolve().parents[2] / "docs/flagship-001" / name / (slug + "-report.pdf")
        if not pdf.is_file():
            raise HTTPException(status_code=404, detail="report not found")
        return FileResponse(str(pdf), media_type="application/pdf", filename=slug + "-report.pdf")

    @router.get("/flagship/{slug}", response_class=HTMLResponse)
    def flagship_other(slug: str) -> Any:
        if slug == "farawave-31mm":
            return farawave_page()
        if _factory_verified(slug):
            page = factory_verified_html(slug)
            if page:
                return HTMLResponse(page)
        name = _SLUGS.get(slug)
        if name:
            data = _load(name)
            ok, _ = _basic_gate(name, data, _pkg(name))
            if ok:
                try:
                    return HTMLResponse(generic_product_html(name))
                except Exception:
                    pass
        from .pages import layout
        return HTMLResponse(layout(title="旗舰档案研究中 · MedRadar", body='<div class="fp" style="padding:34px;max-width:780px;margin:24px auto"><div class="fp-eyebrow">MedRadar Intelligence</div><h1>该旗舰档案仍在研究中</h1><p class="fp-sub">当前公开完成核验的完整技术档案与已核实基础档案；未满足基础资料要求的样本仍在研究更新中，不用占位内容冒充完整档案。</p><p><a href="/flagship">查看旗舰案例中心 →</a> · <a href="/flagship/farawave-31mm">查看 FARAWAVE 31 mm 完整档案 →</a></p></div>', active="flagship"), status_code=404)

_CONTENT_HINTS = (
    ("FARAWAVE-01", ("FARAWAVE", "Farapulse™", "FARAPULSE")),
    ("06-INTELLIVUE-MX850", ("IntelliVue MX850", "MX850")),
    ("07-EVITA-V800", ("Evita V800", "Evita V600")),
    ("05-VOLUSON-SIGNATURE-20", ("Voluson Signature 20", "Sonolyst")),
    ("08-HUGO-RAS", ("Hugo RAS", "HUGO RAS")),
    ("09-HARMONIC-1100", ("HARMONIC 1100", "HARMONIC™ 1100")),
    ("10-MASIMO-ROOT", ("Masimo Root", "Root®")),
    ("02-MICRA-AV2", ("Micra AV2", "MC2AVR1")),
    ("03-TRICLIP-G4", ("TriClip G4", "TriClip™ G4")),
    ("04-EVOQUE", ("EVOQUE", "eVOQUE")),
)

def flagship_content_links_html(html: str) -> str:
    if any(marker in html for marker in ('search-flagship-suggestions', 'paper-product-links', 'id="fp-overview"')):
        return ""
    hits = []
    for fid, needles in _CONTENT_HINTS:
        if any(n in html for n in needles):
            hits.append(fid)
    if not hits:
        return ""
    cards = []
    for fid in hits[:3]:
        slug = SLUGS.get(fid, "")
        d = _load(fid) or {}
        title = str(d.get("title_zh") or fid)
        cards.append('<div class="fp-card"><h3><a href="/flagship/' + _e(slug) + '">' + _e(title) + ' →</a></h3><p class="fp-small">发现相关旗舰技术档案</p></div>')
    return '<section class="card" style="margin:18px 0" id="search-flagship-suggestions"><h2>相关旗舰技术档案</h2>' + '<div class="fp-grid">' + "".join(cards) + '</div></section>'

def inject_flagship_content_links(html: str) -> str:
    block = flagship_content_links_html(html)
    if not block:
        return html
    if "</main>" in html:
        return html.replace("</main>", block + "</main>", 1)
    return html + block
