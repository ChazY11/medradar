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
}
_NAME_TO_SLUG = {v: k for k, v in SLUGS.items()}
_CACHE: dict[str, object] = {}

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
    try:
        value = json.loads((_data_dir() / f"{name}.json").read_text(encoding="utf-8"))
    except Exception:
        value = None
    _CACHE[key] = value
    return value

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

def _src_links(text) -> str:
    raw = _clean(text)
    parts = re.split(r"(S\d{2})", raw)
    out = []
    for part in parts:
        if re.fullmatch(r"S\d{2}", part or ""):
            out.append('<a class="fp-src-ref" href="#src-' + _e(part) + '">' + _e(part) + '</a>')
        else:
            out.append(_e(part))
    return "".join(out)

def _portfolio():
    data = _load("PORTFOLIO") or {}
    return [r for r in (data.get("rows") or []) if isinstance(r, dict)]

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
    if _has_full(row):
        return ("已发布 · 部分核验", "published")
    return ("研究中 · 初步档案", "research")

def _mini_visual() -> str:
    return """<svg class="fp-mini" viewBox="0 0 180 120" role="img" aria-label="FARAWAVE 五瓣电极结构示意（非比例）"><g fill="none" stroke="currentColor" stroke-width="2"><path d="M18 60 H150"/><path d="M80 60 C88 28 112 20 138 24"/><path d="M80 60 C96 34 124 38 142 48"/><path d="M80 60 C100 48 122 54 142 60"/><path d="M80 60 C96 72 124 82 142 88"/><path d="M80 60 C88 92 112 100 138 96"/></g><g fill="currentColor"><circle cx="110" cy="27" r="2.4"/><circle cx="126" cy="25" r="2.4"/><circle cx="139" cy="27" r="2.4"/><circle cx="148" cy="30" r="2.4"/><circle cx="118" cy="39" r="2.4"/><circle cx="134" cy="42" r="2.4"/><circle cx="146" cy="46" r="2.4"/><circle cx="154" cy="49" r="2.4"/><circle cx="122" cy="53" r="2.4"/><circle cx="138" cy="55" r="2.4"/><circle cx="150" cy="59" r="2.4"/><circle cx="158" cy="60" r="2.4"/><circle cx="122" cy="67" r="2.4"/><circle cx="138" cy="69" r="2.4"/><circle cx="150" cy="75" r="2.4"/><circle cx="158" cy="78" r="2.4"/><circle cx="118" cy="81" r="2.4"/><circle cx="134" cy="86" r="2.4"/><circle cx="146" cy="90" r="2.4"/><circle cx="154" cy="94" r="2.4"/></g></svg>"""

def _index_cards(rows, focus=""):
    q = (focus or "").lower()
    cards = []
    for r in rows:
        fid = str(r.get("file") or "")
        slug = SLUGS.get(fid, "")
        title = str(r.get("title_zh") or r.get("title") or fid)
        comp = ""
        data = _load(fid) or {}
        ident = _identity(data) if isinstance(data, dict) else {}
        comp = _company(data) if isinstance(data, dict) else ""
        status, st = _status(r)
        n_present = int(r.get("schema_dimensions_present") or 0)
        total = int(r.get("schema_dimensions_total") or 18)
        pct = int(round(100 * n_present / total)) if total else 0
        tag = '<span class="fp-tag fp-tag--live">旗舰完整档案</span>' if _has_full(r) else '<span class="fp-tag">资料准备中</span>'
        visual = _mini_visual() if _has_full(r) else '<div class="fp-placeholder" aria-hidden="true">研究档案<br>准备中</div>'
        if _has_full(r):
            link = '<a class="fp-card-link" href="/flagship/' + _e(slug) + '">进入完整技术档案 →</a>'
            cls = "fp-card fp-card--featured"
        else:
            link = '<span class="fp-card-link fp-card-link--muted">尚未发布公开产品页</span>'
            cls = "fp-card fp-card--pending"
        focus_cls = " fp-card--focus" if q and ("farawave" in q or fid.lower() == q) and _has_full(r) else ""
        cards.append(f"""<article class="{cls}{focus_cls}">
  <div class="fp-card-visual">{visual}</div>
  <div class="fp-card-body">
    <div class="fp-card-top"><span class="fp-company">{_e(comp or "—")}</span>{tag}</div>
    <h2>{_e(title)}</h2>
    <p class="fp-card-meta">{_e(r.get('primary_id') or '—')} · {_e(r.get('regulatory') or '—')}</p>
    <p class="fp-card-source">来源 {int(r.get('sources') or 0)} 条 · 研究维度 {n_present}/{total}</p>
    <div class="fp-meter" aria-label="研究维度覆盖"><span style="width:{pct}%"></span></div>
    <div class="fp-card-foot">{link}</div>
  </div>
</article>""")
    return "".join(cards)

PAGE_CSS = """
.fp{--fp-bg:#f4f3ee;--fp-card:#fbfaf7;--fp-ink:#10231f;--fp-muted:#5d6d67;--fp-line:#c9d2cc;--fp-accent:#0d5b50;--fp-warm:#a34e2d;background:var(--fp-bg);color:var(--fp-ink);border:1px solid var(--fp-line);border-radius:8px;margin:18px 0 40px;overflow:hidden;font-family:"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif}
.fp *{box-sizing:border-box}.fp a{color:var(--fp-accent)}.fp a:hover{text-decoration:underline}
.fp-hero{padding:34px 40px 26px;border-bottom:1px solid var(--fp-line);background:linear-gradient(180deg,#fbfaf7,#f4f3ee)}
.fp-eyebrow{font-size:12px;letter-spacing:.12em;text-transform:uppercase;color:var(--fp-muted);font-weight:700}
.fp h1{font-size:clamp(30px,4.6vw,58px);line-height:1.1;letter-spacing:-.03em;margin:12px 0 12px;max-width:20ch;font-weight:700;color:var(--fp-ink)}
.fp-sub{font-size:16px;line-height:1.7;color:var(--fp-muted);max-width:78ch;margin:0}
.fp-chips{display:flex;flex-wrap:wrap;gap:8px;margin:20px 0 0}
.fp-chip{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--fp-line);background:#fff;padding:5px 10px;border-radius:999px;font-size:12px;color:var(--fp-ink);text-decoration:none}
.fp-chip b{font-weight:700}.fp-chip--accent{border-color:var(--fp-accent);color:var(--fp-accent)}
.fp-actions{display:flex;flex-wrap:wrap;gap:10px;margin-top:22px}.fp-btn{display:inline-flex;align-items:center;min-height:42px;padding:8px 14px;border:1px solid var(--fp-ink);background:var(--fp-ink);color:#fff!important;text-decoration:none;font-weight:700;font-size:14px}.fp-btn--ghost{background:transparent;color:var(--fp-ink)!important}.fp-btn:hover{text-decoration:none;opacity:.9}
.fp-layout{display:grid;grid-template-columns:220px minmax(0,1fr);gap:0;align-items:start}.fp-side{position:sticky;top:12px;padding:22px 18px;border-right:1px solid var(--fp-line);font-size:13px}.fp-side b{display:block;font-size:11px;letter-spacing:.1em;color:var(--fp-muted);margin-bottom:10px}.fp-side a{display:block;padding:6px 8px;color:var(--fp-ink);text-decoration:none;border-left:2px solid transparent}.fp-side a:hover{border-color:var(--fp-accent);background:#eeece5}.fp-main{min-width:0;padding:6px 34px 36px}.fp-section{padding:28px 0;border-bottom:1px solid var(--fp-line);scroll-margin-top:16px}.fp-section:last-child{border-bottom:0}.fp-kicker{font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--fp-muted);font-weight:700}.fp h2{font-size:24px;line-height:1.25;letter-spacing:-.02em;margin:6px 0 14px}.fp h3{font-size:16px;margin:18px 0 8px}.fp p{line-height:1.72}.fp-muted{color:var(--fp-muted)}.fp-small{font-size:12px;color:var(--fp-muted)}
.fp-visual{position:relative;border:1px solid var(--fp-line);background:#fff;border-radius:4px;padding:14px;margin:16px 0}.fp-visual svg{display:block;width:100%;height:auto;max-height:390px}.fp-visual-tools{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:8px}.fp-toggle{min-height:36px;padding:5px 12px;border:1px solid var(--fp-line);background:#fff;color:var(--fp-ink);cursor:pointer;font:inherit;font-size:12px}.fp-toggle[aria-pressed="true"]{background:var(--fp-accent);border-color:var(--fp-accent);color:#fff}.fp-note{font-size:12px;color:var(--fp-muted);margin:8px 0 0}.fp-comp-list{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}.fp-comp{border:1px solid var(--fp-line);background:#fff;padding:4px 9px;border-radius:999px;font-size:12px;cursor:pointer;font:inherit}.fp-comp:focus-visible,.fp-toggle:focus-visible{outline:2px solid var(--fp-accent);outline-offset:2px}
.fp-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.fp-card{border:1px solid var(--fp-line);background:var(--fp-card);padding:16px;border-radius:4px}.fp-card h3{margin:0 0 6px;font-size:15px}.fp-card p{margin:0 0 6px;font-size:13px}.fp-card .fp-small{margin:0}
.fp-id{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));border:1px solid var(--fp-line);background:#fff}.fp-id div{padding:12px 14px;border-bottom:1px solid var(--fp-line);min-width:0}.fp-id div:nth-child(odd){border-right:1px solid var(--fp-line)}.fp-id dt{font-size:11px;letter-spacing:.06em;color:var(--fp-muted);text-transform:uppercase}.fp-id dd{margin:4px 0 0;font-size:14px;font-weight:600;overflow-wrap:anywhere}.fp-id a{font-weight:600}
.fp-table-wrap{overflow-x:auto;border:1px solid var(--fp-line);background:#fff;border-radius:4px}.fp-table{width:100%;border-collapse:collapse;min-width:720px;font-size:13px;line-height:1.55}.fp-table th{text-align:left;background:#eef0eb;font-size:11px;letter-spacing:.04em;padding:10px 10px;border-bottom:1px solid var(--fp-line);white-space:nowrap}.fp-table td{padding:10px 10px;border-bottom:1px solid #e3e7e1;vertical-align:top}.fp-table tr:last-child td{border-bottom:0}.fp-table td.v{font-weight:700;color:var(--fp-ink);min-width:130px}.fp-table .fp-src-ref{display:inline-block;margin:0 1px;font-family:ui-monospace,Consolas,monospace;font-size:12px}
.fp-fact summary{cursor:pointer;list-style:none;display:block}.fp-fact summary::-webkit-details-marker{display:none}.fp-fact summary::after{content:"＋ 查看证据";display:block;margin-top:5px;font-size:11px;color:var(--fp-accent);font-weight:600}.fp-fact[open] summary::after{content:"－ 收起证据"}.fp-fact-body{margin-top:8px;padding:10px 12px;border-left:3px solid var(--fp-accent);background:#f2f6f2;font-size:12px;line-height:1.65;color:var(--fp-muted)}.fp-fact-body b{color:var(--fp-ink)}
.fp-timeline{position:relative;margin:8px 0 0;padding:0;list-style:none}.fp-timeline li{display:grid;grid-template-columns:112px minmax(0,1fr);gap:14px;padding:12px 0;border-top:1px solid var(--fp-line);font-size:14px}.fp-timeline time{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:var(--fp-muted)}.fp-timeline b{display:block;font-size:14px}.fp-timeline p{margin:3px 0 0;font-size:13px;color:var(--fp-muted)}
.fp-src-list{display:grid;gap:8px}.fp-src-item{border:1px solid var(--fp-line);background:#fff;border-radius:4px;padding:12px 14px;scroll-margin-top:60px}.fp-src-item summary{cursor:pointer;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.fp-src-id{font-family:ui-monospace,Consolas,monospace;font-weight:700;color:var(--fp-accent)}.fp-src-title{font-weight:600;font-size:14px}.fp-src-meta{font-size:12px;color:var(--fp-muted)}.fp-src-body{padding-top:10px;margin-top:8px;border-top:1px solid var(--fp-line);font-size:13px;line-height:1.65}.fp-grade{display:inline-block;border:1px solid var(--fp-line);border-radius:3px;padding:1px 6px;font-size:11px;font-weight:700}.fp-grade--a{background:#e3f2e8;border-color:#93c5a3}.fp-grade--b{background:#f4efdc;border-color:#d8c68a}.fp-grade--c{background:#f2ece6}.fp-grade--unknown{background:#f3e7df;border-color:#dfb39d}
.fp-alert{border:1px solid #d9b6a6;background:#fbf3ed;padding:14px 16px;border-radius:4px;font-size:13px;line-height:1.65}.fp-alert b{color:var(--fp-warm)}.fp-unknowns li{margin:0 0 7px;line-height:1.6;font-size:13px}.fp-refs a{word-break:break-word}
.fp-index-head{padding:32px 40px 24px;border-bottom:1px solid var(--fp-line);background:linear-gradient(180deg,#fbfaf7,#f4f3ee)}.fp-index-head h1{max-width:24ch}.fp-index-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px;padding:26px 40px 36px}.fp-card{display:flex;flex-direction:column;min-width:0}.fp-card--featured{border-color:var(--fp-accent);box-shadow:0 4px 18px rgba(13,91,80,.08)}.fp-card--focus{outline:2px solid var(--fp-accent);outline-offset:2px}.fp-card-visual{height:122px;display:flex;align-items:center;justify-content:center;background:#eaf0eb;border-bottom:1px solid var(--fp-line);color:var(--fp-accent)}.fp-mini{width:100%;height:118px}.fp-placeholder{font-size:12px;letter-spacing:.08em;color:var(--fp-muted);text-align:center;line-height:1.6}.fp-card-body{padding:16px}.fp-card-top{display:flex;justify-content:space-between;gap:8px;align-items:center;font-size:11px;letter-spacing:.04em;text-transform:uppercase;color:var(--fp-muted)}.fp-company{font-weight:700}.fp-tag{display:inline-block;border:1px solid var(--fp-line);border-radius:999px;padding:2px 7px;font-size:11px;color:var(--fp-muted);white-space:nowrap}.fp-tag--live{border-color:#8bb6a6;color:var(--fp-accent);background:#eef7f2}.fp-card h2{font-size:19px;line-height:1.3;margin:10px 0 8px;max-width:none}.fp-card-meta{font-size:12px;color:var(--fp-muted);font-family:ui-monospace,Consolas,monospace;margin:0 0 8px}.fp-card-source{font-size:12px;color:var(--fp-muted);margin:0 0 10px}.fp-meter{height:4px;background:#e2e7e2;overflow:hidden;margin:0 0 14px}.fp-meter span{display:block;height:100%;background:var(--fp-accent)}.fp-card-link{font-weight:700;font-size:13px;text-decoration:none}.fp-card-link--muted{color:var(--fp-muted);font-weight:500}.fp-focusbox{margin:0 40px;border:1px solid var(--fp-line);background:#fff;padding:14px 16px;font-size:13px;line-height:1.7}.fp-focusbox b{color:var(--fp-accent)}.fp-index-search{display:flex;gap:8px;max-width:600px;margin-top:18px}.fp-index-search input{flex:1;min-width:0;min-height:44px;border:1px solid var(--fp-line);padding:8px 12px;font:inherit;background:#fff}.fp-index-search button{min-height:44px;padding:8px 16px;border:1px solid var(--fp-accent);background:var(--fp-accent);color:#fff;font:inherit;font-weight:700;cursor:pointer}
.fp-mobile-toc{display:none;margin:12px 0;border:1px solid var(--fp-line);background:#fff}.fp-mobile-toc summary{padding:12px 14px;cursor:pointer;font-weight:700}.fp-mobile-toc a{display:block;padding:8px 14px;border-top:1px solid var(--fp-line);text-decoration:none}
.fp-print{display:inline-flex}.fp-json{font-family:ui-monospace,Consolas,monospace;font-size:12px;white-space:pre-wrap;overflow-wrap:anywhere}
.fp-mode{display:flex;flex-wrap:wrap;gap:6px;margin-top:14px;align-items:center}.fp-mode span{font-size:11px;color:var(--fp-muted);letter-spacing:.06em}.fp-mode button{min-height:34px;padding:4px 10px;border:1px solid var(--fp-line);background:#fff;color:var(--fp-ink);font:inherit;font-size:12px;cursor:pointer}.fp-mode button[aria-pressed="true"]{background:var(--fp-accent);border-color:var(--fp-accent);color:#fff}.fp-filter{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 14px}.fp-filter button{min-height:34px;padding:4px 10px;border:1px solid var(--fp-line);background:#fff;color:var(--fp-ink);font:inherit;font-size:12px;cursor:pointer}.fp-filter button[aria-pressed="true"]{background:var(--fp-accent);border-color:var(--fp-accent);color:#fff}.fp-filter-count{font-size:12px;color:var(--fp-muted);align-self:center;margin-left:4px}@media(max-width:980px){.fp-layout{grid-template-columns:1fr}.fp-side{display:none}.fp-mobile-toc{display:block}.fp-main{padding:2px 20px 28px}.fp-hero,.fp-index-head{padding:24px 20px}.fp-index-grid{padding:20px;grid-template-columns:1fr}.fp-grid{grid-template-columns:1fr}.fp-focusbox{margin:0 20px}}
@media(max-width:520px){.fp h1{font-size:31px}.fp h2{font-size:21px}.fp-id{grid-template-columns:1fr}.fp-id div:nth-child(odd){border-right:0}.fp-timeline li{grid-template-columns:1fr;gap:2px}.fp-actions .fp-btn{flex:1 1 auto;justify-content:center}.fp-index-search{flex-direction:column}.fp-index-search button{width:100%}.fp-main{padding-left:14px;padding-right:14px}.fp-hero,.fp-index-head{padding-left:16px;padding-right:16px}}
@media print{.fp-side,.fp-mobile-toc,.fp-actions,.fp-toggle{display:none!important}.fp{border:0}.fp-layout{display:block}.fp-main{padding:0}.fp-section{break-inside:avoid}.fp{background:#fff}}
"""

def _visual_block() -> str:
    # Original schematic, not a vendor drawing. Flower vs basket toggled with tiny JS.
    return """<div class="fp-visual" id="fp-visual">
  <div class="fp-visual-tools">
    <button class="fp-toggle" type="button" id="fp-flower" aria-pressed="true">花瓣形态（flower）</button>
    <button class="fp-toggle" type="button" id="fp-basket" aria-pressed="false">篮状形态（basket）</button>
    <span class="fp-small">31 mm · 5 splines · 20 electrodes</span>
  </div>
  <svg id="fp-svg" viewBox="0 0 760 420" role="img" aria-label="FARAWAVE 五瓣式五支条电极布局原创技术示意图（非比例）">
    <defs><linearGradient id="fpShaft" x1="0" x2="1"><stop offset="0" stop-color="#c7d2cc"/><stop offset="1" stop-color="#eef2ed"/></linearGradient></defs>
    <g id="fp-basket-shape" opacity="0">
      <path d="M570 210 C470 60 330 60 235 210 C330 360 470 360 570 210" fill="none" stroke="#0d5b50" stroke-width="5"/>
      <path d="M570 210 C480 130 350 130 265 210" fill="none" stroke="#0d5b50" stroke-width="3" opacity=".55"/>
      <path d="M570 210 C480 185 350 185 265 210" fill="none" stroke="#0d5b50" stroke-width="3" opacity=".55"/>
      <path d="M570 210 C480 240 350 240 265 210" fill="none" stroke="#0d5b50" stroke-width="3" opacity=".55"/>
      <path d="M570 210 C480 290 350 290 265 210" fill="none" stroke="#0d5b50" stroke-width="3" opacity=".55"/>
    </g>
    <g id="fp-flower-shape">
      <path d="M570 210 C430 210 360 192 300 160 C270 144 230 128 190 128" fill="none" stroke="#0d5b50" stroke-width="5"/>
      <path d="M570 210 C440 184 370 150 335 112 C313 88 280 66 245 58" fill="none" stroke="#0d5b50" stroke-width="5"/>
      <path d="M570 210 C450 210 390 210 345 210 C310 210 265 210 230 210" fill="none" stroke="#0d5b50" stroke-width="5"/>
      <path d="M570 210 C440 236 370 270 335 308 C313 332 280 354 245 362" fill="none" stroke="#0d5b50" stroke-width="5"/>
      <path d="M570 210 C430 210 360 228 300 260 C270 276 230 292 190 292" fill="none" stroke="#0d5b50" stroke-width="5"/>
    </g>
    <g id="fp-electrodes"></g>
    <rect x="565" y="202" width="170" height="16" rx="8" fill="url(#fpShaft)" stroke="#8da097"/>
    <rect x="700" y="198" width="36" height="24" rx="5" fill="#30453d"/>
    <text x="590" y="248" font-size="13" fill="#5d6d67">导管主体 / shaft</text>
    <text x="48" y="400" font-size="13" fill="#5d6d67">FARAWAVE 1.0 · 31 mm · REF M004PF41M401</text>
    <text x="48" y="28" font-size="12" fill="#a34e2d">原创技术示意 · 非比例 · 非厂商图纸或实物照片</text>
  </svg>
  <p class="fp-note">示意图仅表达公开的“五瓣式、5 条 spline、20 个电极、31 mm、篮状/花瓣形态”结构关系，不代表真实比例、内部结构、材料、公差或工程 CAD；详情以 IFU/SSED 与原始来源为准。</p>
  <div class="fp-comp-list" aria-label="结构组件">
    <button class="fp-comp" type="button" data-comp="shaft">导管主体</button>
    <button class="fp-comp" type="button" data-comp="splines">五瓣式支架</button>
    <button class="fp-comp" type="button" data-comp="electrodes">20 个电极</button>
    <button class="fp-comp" type="button" data-comp="generator">配套发生器</button>
  </div>
  <p class="fp-note" id="fp-comp-detail">点击组件查看公开说明；蓝色高亮为示意部件。</p>
</div>
<script>
(function(){
  var svg=document.getElementById('fp-svg'); if(!svg) return;
  var flower=document.getElementById('fp-flower-shape'), basket=document.getElementById('fp-basket-shape');
  var ef=document.getElementById('fp-flower'), eb=document.getElementById('fp-basket');
  var eg=document.getElementById('fp-electrodes');
  function dots(mode){
    var pts=[]; var n=5, per=4;
    for(var i=0;i<n;i++){
      var a=-90 + i*(360/n);
      for(var j=0;j<per;j++){
        var r = mode==='basket' ? (150 + j*18) : (86 + j*25);
        var spread = mode==='basket' ? 14 : 58;
        var rad=(a + (j-(per-1)/2)*spread)*Math.PI/180;
        var cx=390 + Math.cos(rad)*r, cy=210 + Math.sin(rad)*r;
        pts.push('<circle class="fp-el" cx="'+cx.toFixed(1)+'" cy="'+cy.toFixed(1)+'" r="6" fill="#0d5b50" stroke="#fff" stroke-width="2"/>');
      }
    }
    eg.innerHTML=pts.join('');
  }
  function setMode(mode){
    flower.setAttribute('opacity', mode==='flower'?'1':'0'); basket.setAttribute('opacity', mode==='basket'?'1':'0');
    ef.setAttribute('aria-pressed', mode==='flower'?'true':'false'); eb.setAttribute('aria-pressed', mode==='basket'?'true':'false'); dots(mode);
  }
  if(ef && eb){ ef.addEventListener('click', function(){setMode('flower');}); eb.addEventListener('click', function(){setMode('basket');}); }
  setMode('flower');
  var info={shaft:'导管轴公开外径 12F；可用长度约 115 cm（厂商页，证据等级 C）；材料/内部结构未披露。',splines:'公开结构为 5 条 spline 的篮状/花瓣式远端；示意未按真实比例绘制。',electrodes:'公开记录为 20 个电极（5 splines × 4 electrodes）；电极合金、厚度与绝缘材料未披露。',generator:'配套系统为 FARASTAR PFA Generator、连接电缆与 FARADRIVE 可调弯鞘（兼容性见 IFU）；FARAWAVE NAV 属于系统家族成员，不等同本型号。'};
  document.querySelectorAll('.fp-comp').forEach(function(b){ b.addEventListener('click', function(){ document.querySelectorAll('.fp-comp').forEach(function(x){x.style.borderColor='';x.style.color='';}); b.style.borderColor='#0d5b50'; b.style.color='#0d5b50'; document.getElementById('fp-comp-detail').textContent=info[b.dataset.comp]||''; }); });
})();
</script>"""

def _section(sid, kicker, title, inner):
    return f'<section class="fp-section" id="{sid}"><div class="fp-kicker">{kicker}</div><h2>{title}</h2>{inner}</section>'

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
        ("制造商", ident.get("manufacturer") or "—"),
        ("监管申请人", ident.get("regulatory_applicant") or ident.get("manufacturer") or "—"),
        ("产品家族", ident.get("product_family") or data.get("title_zh") or "—"),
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

def _specs_table(data):
    specs = data.get("specifications") or []
    if not specs: return '<p class="fp-muted">公开参数尚未整理，详见证据中心。</p>'
    out=['<div class="fp-table-wrap"><table class="fp-table"><thead><tr><th>参数</th><th>公开值</th><th>适用范围/条件</th><th>证据</th></tr></thead><tbody>']
    for s in specs:
        if not isinstance(s, dict): continue
        val = _e(s.get("value") or "未披露")
        unit = (" " + _e(s.get("unit"))) if s.get("unit") else ""
        ev = (f'<details class="fp-fact"><summary>查看证据</summary><div class="fp-fact-body">'
              f'<b>原始值</b>：{val}{unit}<br><b>适用型号</b>：{_e(s.get("applies_to") or "—")}<br>'
              f'<b>条件</b>：{_e(s.get("condition") or "—")}<br><b>来源</b>：{_src_links(s.get("source") or "未标注")}'
              f'<br><b>证据等级</b>：{_e(s.get("grade") or "unknown")} · <b>状态</b>：{_e(s.get("status") or "—")}</div></details>')
        out.append(f'<tr><td class="v">{_e(s.get("parameter") or "—")}</td><td>{val}{unit}</td><td>{_e(s.get("applies_to") or "—")}<br><span class="fp-small">{_e(s.get("condition") or "")}</span></td><td>{ev}</td></tr>')
    out.append('</tbody></table></div><p class="fp-note">每行“查看证据”包含原始值、适用型号、条件、来源与证据等级；来源编号可跳转到下方原始证据中心。未公开项不填入推测数值。</p>')
    return "".join(out)

def _components(data):
    rows = data.get("system_components") or []
    out=[]
    for c in rows:
        if not isinstance(c, dict): continue
        out.append(f'<div class="fp-card"><h3>{_e(c.get("component") or "—")}</h3><p>{_e(c.get("role") or "—")}</p><p class="fp-small">来源 {_src_links(c.get("source") or "—")} · 等级 {_e(c.get("grade") or "—")}</p></div>')
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">尚未整理。</p>') + '</div>'

def _principle(data):
    p=data.get("technology_principle") or {}
    work=data.get("workflow") or []
    steps="".join(f'<li>{_e(x if isinstance(x,str) else _clean(x))}</li>' for x in work)
    return f"""<div class="fp-grid">
<div class="fp-card"><h3>医学工程通用原理</h3><p>{_e(p.get('generic_principle') or '—')}</p></div>
<div class="fp-card"><h3>本产品公开实现</h3><p>{_e(p.get('product_specific_disclosed') or '—')}</p></div>
<div class="fp-card"><h3>未公开/不写成事实</h3><p>{_e(p.get('not_disclosed') or '—')}</p></div>
<div class="fp-card"><h3>工作流程（公开描述）</h3><ol>{steps or '<li>尚未整理</li>'}</ol></div>
</div><p class="fp-note">通用原理用于理解技术路线，不代表本产品专有参数；涉及电场、波形或材料的具体实现，仅以公开原始文件为准。</p>"""

def _timeline(data):
    ev=[]
    reg=data.get("regulatory") or {}
    if reg.get("original_approval"): ev.append((reg.get("original_approval"), "FDA PMA 原始批准", reg.get("original_decision") or "", "S04/S06"))
    for s in reg.get("key_supplements") or []:
        if isinstance(s, dict) and s.get("date"): ev.append((s.get("date"), f"PMA P230030/{s.get('s') or '补充'}", s.get("summary") or s.get("reason") or "", "S06"))
    for r in data.get("recalls") or []:
        if isinstance(r, dict):
            if r.get("event_date_initiated"): ev.append((r.get("event_date_initiated"), f"召回 {r.get('number') or ''} 发起", (r.get("reason") or "")[:160], _clean(r.get("sources") or "")))
            if r.get("event_date_posted"): ev.append((r.get("event_date_posted"), f"召回 {r.get('number') or ''} 公示", "FDA 召回公告发布", _clean(r.get("sources") or "")))
    for t in data.get("clinical_trials") or []:
        if isinstance(t, dict):
            if t.get("start"): ev.append((t.get("start"), f"{t.get('acronym') or t.get('nct') or '临床试验'} 开始", t.get("title") or "", _clean(t.get("sources") or "")))
            if t.get("primary_completion"): ev.append((t.get("primary_completion"), f"{t.get('acronym') or t.get('nct') or '临床试验'} 主要完成", "研究状态：" + str(t.get("status") or "—"), _clean(t.get("sources") or "")))
    for g in data.get("generation_evolution") or []:
        if isinstance(g, dict) and g.get("label"):
            ev.append(("产品代际", g.get("label"), g.get("relation") or "", _clean(g.get("evidence") or g.get("source") or "")))
    def key(x):
        return str(x[0] or "9999")
    ev.sort(key=key)
    out=[]
    for date,title,desc,src in ev:
        out.append(f'<li><time>{_e(date)}</time><div><b>{_e(title)}</b><p>{_e(desc)} <span class="fp-small">来源 {_src_links(src)}</span></p></div></li>')
    date_note = '<p class="fp-note">时间轴按公开记录的发生/批准/发布日期排列；MedRadar 收录日期与原始发生日期分开标注。公告日期、批准日期与召回发起日期不混用。</p>'
    return '<ul class="fp-timeline">' + ("".join(out) or '<li><time>—</time><div>暂无结构化时间轴记录</div></li>') + '</ul>' + date_note

def _premarket(data):
    out=[]
    for p in data.get("premarket_verification") or []:
        if isinstance(p, dict): out.append(f'<div class="fp-card"><h3>{_e(p.get("category") or "验证")}</h3><p>{_e(p.get("evidence") or "—")}</p><p class="fp-small">等级 {_e(p.get("grade") or "—")} · {_e(p.get("status") or "—")}</p></div>')
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">尚未整理。</p>') + '</div>'

def _trials(data):
    out=[]
    for t in data.get("clinical_trials") or []:
        if not isinstance(t, dict): continue
        eff=t.get("primary_effectiveness") or {}; saf=t.get("primary_safety") or {}
        out.append(f'<div class="fp-card"><h3>{_e(t.get("acronym") or t.get("nct") or "试验")} · {_e(t.get("nct") or "")}</h3><p>{_e(t.get("title") or "")}</p><p><b>设计</b>：{_e(t.get("design") or "—")}</p><p><b>入组</b>：{_e(t.get("enrollment") or "—")} · <b>状态</b>：{_e(t.get("status") or "—")}</p><p><b>主要有效性</b>：{_e(eff.get("result") or eff.get("endpoint") or "—")}</p><p><b>主要安全性</b>：{_e(saf.get("endpoint") or "—")} {_e(saf.get("events") or saf.get("result") or "")}</p><p class="fp-small">局限：{_e(_clean(t.get("limitations") or "—"))} · 来源 {_src_links(_clean(t.get("sources") or ""))}</p></div>')
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">暂无临床研究记录。</p>') + '</div>'

def _literature(data):
    out=[]
    for l in data.get("literature") or []:
        if isinstance(l, dict):
            pmid=l.get("pmid") or ""
            link=f'<a href="https://pubmed.ncbi.nlm.nih.gov/{_e(pmid)}/" target="_blank" rel="noopener noreferrer">PMID {_e(pmid)} ↗</a>' if pmid else ''
            out.append(f'<div class="fp-card"><h3>{_e(l.get("title") or "—")}</h3><p class="fp-small">{_e(l.get("journal") or "")} · {_e(l.get("authors") or "")}</p><p>类型/关系：{_e(l.get("relation") or "—")}</p><p class="fp-small">{link} · 等级 {_e(l.get("grade") or "—")} · 来源 {_src_links(l.get("source") or "")}</p></div>')
    for p in data.get("patent_candidates") or []:
        if isinstance(p, dict):
            out.append(f'<div class="fp-card"><h3>{_e(p.get("publication_number") or "候选专利")} · {_e(p.get("assignee") or "")}</h3><p>{_e(p.get("title") or "")}</p><p class="fp-small">关系：{_e(p.get("relation_to_product") or "候选相关")} · 状态：{_e(p.get("status") or "—")} · 等级 {_e(p.get("evidence_grade") or "—")}</p><p class="fp-small"><a href="{_e(p.get("url") or "#")}" target="_blank" rel="noopener noreferrer">打开专利原件 ↗</a></p></div>')
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">暂无专利/论文记录。</p>') + '</div><p class="fp-note">专利仅为候选关系，不等同于 FTO 或侵权结论；论文关系区分直接相关、背景与独立验证。</p>'

def _postmarket(data):
    pm=data.get("postmarket_maude") or {}
    a=pm.get("maude_31mm_analysis") or {}
    ets=a.get("event_type") or {}
    out=[f'<div class="fp-alert"><b>读法警示</b>：{_e(pm.get("caveat") or "报告数不等于发生率；没有分母，不能计算故障率。")}</div>']
    out.append(f'<div class="fp-grid" style="margin-top:12px"><div class="fp-card"><h3>宽口径品牌检索</h3><p>总数 <b>{_e(pm.get("total_at_query") or "—")}</b>；包含所有 FARAWAVE 品牌变体与报告类型，不是单一型号计数。</p></div><div class="fp-card"><h3>31 mm 品牌词分析</h3><p>总数 <b>{_e(a.get("total") or "—")}</b> · 事件类型：{_e(_clean(ets) or "—")}</p><p class="fp-small">精确 UDI 命中 {_e(a.get("udi_exact_target") or "—")}；这是报告记录，不是发生率。</p></div></div>')
    for r in data.get("recalls") or []:
        if isinstance(r, dict):
            batches="、".join(str(b) for b in (r.get("batch_numbers") or [])[:6])
            more=len(r.get("batch_numbers") or [])-6
            out.append(f'<div class="fp-alert" style="margin-top:12px"><b>重点召回 {_e(r.get("number") or "")}</b> · 产品 <b>{_e(r.get("product") or "")}</b> · UDI {_e(r.get("udi_di") or "—")}<br>发起 {_e(r.get("event_date_initiated") or "—")} · 公示 {_e(r.get("event_date_posted") or "—")} · 状态 {_e(r.get("status") or "—")}<br><b>问题</b>：{_e(r.get("reason") or "—")}<br><b>公开根因类别</b>：{_e(r.get("root_cause") or "—")}<br><b>措施</b>：{_e(r.get("action") or "—")}<br><b>受影响批次（示例）</b>：{_e(batches)}{(" 等共 " + str(len(r.get("batch_numbers") or [])) + " 个") if more>0 else ""}<br><span class="fp-small">来源 {_src_links(_clean(r.get("sources") or ""))} · {_e(r.get("limits") or "")}</span></div>')
    return "".join(out)

def _competitors(data):
    out=[]
    for c in data.get("competitors") or []:
        if isinstance(c, dict):
            out.append(f'<div class="fp-card"><h3>{_e(c.get("competitor") or "—")}</h3><p>{_e(c.get("status") or "—")}</p><p class="fp-small">PMA {_e(c.get("pma") or "—")} · 产品码 {_e(c.get("product_code") or "—")} · 等级 {_e(c.get("evidence_grade") or "—")} · 来源 {_src_links(_clean(c.get("sources") or ""))}</p></div>')
    return '<div class="fp-grid">' + ("".join(out) or '<p class="fp-muted">竞品数据尚未整理。</p>') + '</div><p class="fp-note">竞品比较需同口径；不同试验设计、人群与终点不能直接横向比较。</p>'

def _unknowns(data):
    u=data.get("unknowns") or []; c=data.get("conflicts") or []
    ul="".join(f'<li>{_e(x)}</li>' for x in u)
    cl="".join(f'<li>{_e(x if isinstance(x,str) else _clean(x))}</li>' for x in c)
    return f'<div class="fp-card"><h3>尚未公开 / 无法确认</h3><ul class="fp-unknowns">{ul or "<li>暂无</li>"}</ul></div><div class="fp-card" style="margin-top:12px"><h3>来源冲突与处理</h3><ul class="fp-unknowns">{cl or "<li>暂无</li>"}</ul></div>'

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
        title=_e(s.get("title") or sid)
        title_html=f'<a href="{_e(url)}" target="_blank" rel="noopener noreferrer">{title} ↗</a>' if url.startswith(("http://","https://")) else title
        out.append(f'<details class="fp-src-item" data-cat="{cat(s)}" id="src-{_e(sid)}"><summary><span class="fp-src-id">{_e(sid)}</span><span class="fp-src-title">{title_html}</span><span class="fp-grade {gcls}">证据 {_e(grade.upper())}</span><span class="fp-src-meta">{_e(s.get("publisher") or "")} · {_e(s.get("type") or "")}</span></summary><div class="fp-src-body"><b>支持内容</b>：{_e(s.get("note") or s.get("supports") or "—")}<br><b>来源 / 读取状态</b>：{_e(s.get("origin") or "—")}</div></details>')
    bar='<div class="fp-filter" role="group" aria-label="证据分类"><button type="button" data-ev="all" aria-pressed="true">全部</button><button type="button" data-ev="regulatory" aria-pressed="false">监管</button><button type="button" data-ev="clinical" aria-pressed="false">临床</button><button type="button" data-ev="literature" aria-pressed="false">论文</button><button type="button" data-ev="patent" aria-pressed="false">专利</button><button type="button" data-ev="safety" aria-pressed="false">安全</button><button type="button" data-ev="company" aria-pressed="false">企业/其他</button><span class="fp-filter-count" id="fp-filter-count"></span></div>'
    return bar + '<div class="fp-src-list">' + ("".join(out) or '<p class="fp-muted">暂无来源。</p>') + '</div>'

def _sections(data):
    ident=_identity(data)
    side=[("fp-overview","概览"),("fp-visual","结构探索"),("fp-identity","精确身份"),("fp-specs","参数与证据"),("fp-system","系统与配套"),("fp-principle","工作原理"),("fp-timeline","技术演进"),("fp-premarket","工程验证"),("fp-trials","临床证据"),("fp-literature","专利与论文"),("fp-postmarket","上市后风险"),("fp-competitors","竞争产品"),("fp-unknowns","未知与争议"),("fp-evidence","证据中心")]
    toc="".join(f'<a href="#{sid}">{label}</a>' for sid,label in side)
    body=[]
    body.append(_section("fp-overview","01 · Product overview","FARAWAVE 1.0 · 31 mm Pulsed Field Ablation Catheter", f'<p>{_e(data.get("indications",{}).get("original_approval") or "用于药物难治性、复发性、症状性阵发性心房颤动的肺静脉隔离（依据原始批准标签；具体适应证以 IFU/SSED 为准）。")}</p><div class="fp-chips">{_id_links(data,ident)}</div><div class="fp-alert" style="margin-top:14px"><b>读这篇档案前</b>：FARAWAVE 1.0 31 mm 是波士顿科学 FARAPULSE PFA 系统的导管组件；ADVENT 为系统级研究，不能等同于单一 31 mm 型号的独立临床结果。未公开的工程细节不会用推测补齐。</div>'))
    body.append(_section("fp-visual","02 · Structure explorer","产品外观与结构探索", _visual_block()))
    body.append(_section("fp-identity","03 · Exact identity","精确身份卡", _ids_table(data,ident)))
    body.append(_section("fp-specs","04 · Specification database","核心参数数据库", _specs_table(data)))
    body.append(_section("fp-system","05 · System architecture","产品结构与配套系统", _components(data)))
    body.append(_section("fp-principle","06 · Mechanism","技术原理与工作流程", _principle(data)))
    body.append(_section("fp-timeline","07 · Evolution & regulation","产品技术演进时间轴", _timeline(data)))
    body.append(_section("fp-premarket","08 · Engineering verification","工程验证与 FDA 审评", _premarket(data)))
    body.append(_section("fp-trials","09 · Clinical evidence","临床证据：ADVENT / ADVANTAGE AF", _trials(data)))
    body.append(_section("fp-literature","10 · Patents & literature","专利与学术研究", _literature(data)))
    body.append(_section("fp-postmarket","11 · Postmarket safety","上市后风险与重点召回 Z-2278-2025", _postmarket(data)))
    body.append(_section("fp-competitors","12 · Landscape","竞争产品与技术路线", _competitors(data)))
    body.append(_section("fp-unknowns","13 · Unknowns & conflicts","未知、争议与研发启示", _unknowns(data)))
    body.append(_section("fp-evidence","14 · Evidence center","原始证据中心", _sources(data)))
    return f'<div class="fp-layout"><aside class="fp-side"><b>ON THIS PAGE</b>{toc}</aside><div class="fp-main"><details class="fp-mobile-toc"><summary>本页目录 / 章节</summary>{toc}</details>{"".join(body)}</div></div>'

PRODUCT_JS = r'''<script>
(function(){
  var root=document.querySelector('.fp'); if(!root) return;
  var modeBtns=root.querySelectorAll('[data-depth]'); var sections=Array.from(root.querySelectorAll('.fp-section'));
  var visible={brief:['fp-overview','fp-identity','fp-postmarket'],study:['fp-overview','fp-visual','fp-identity','fp-specs','fp-trials','fp-postmarket','fp-evidence']};
  function setDepth(mode){
    modeBtns.forEach(function(b){b.setAttribute('aria-pressed', b.dataset.depth===mode?'true':'false');});
    sections.forEach(function(s){ s.hidden = mode!=='all' && !(visible[mode]||[]).includes(s.id); });
    root.querySelectorAll('.fp-side a,.fp-mobile-toc a').forEach(function(a){ var sec=document.getElementById((a.getAttribute('href')||'').slice(1)); a.hidden=sec?!!sec.hidden:false; });
  }
  modeBtns.forEach(function(b){ b.addEventListener('click',function(){setDepth(b.dataset.depth);}); });
  var fbtns=root.querySelectorAll('[data-ev]'); var items=root.querySelectorAll('.fp-src-item'); var count=document.getElementById('fp-filter-count');
  function setFilter(cat){
    fbtns.forEach(function(b){b.setAttribute('aria-pressed', b.dataset.ev===cat?'true':'false');});
    var n=0; items.forEach(function(el){ var on=cat==='all'||el.dataset.cat===cat; el.hidden=!on; if(on)n++; });
    if(count) count.textContent='显示 '+n+' / '+items.length+' 条';
  }
  fbtns.forEach(function(b){ b.addEventListener('click',function(){setFilter(b.dataset.ev);}); });
  setFilter('all');
})();
</script>'''

def product_html(data) -> str:
    from .pages import layout
    ident=_identity(data)
    title = data.get("title_zh") or data.get("title_en") or "旗舰技术档案"
    body = f'''<style>{PAGE_CSS}</style><div class="fp">
<div class="fp-hero">
  <div class="fp-eyebrow">MedRadar Intelligence · Flagship Device Intelligence</div>
  <h1>{_e(title)}</h1>
  <p class="fp-sub">{_e(data.get("title_en") or "")}</p>
  <div class="fp-chips">{_id_links(data, ident)}</div>
  <div class="fp-actions"><a class="fp-btn" href="#fp-evidence">查看原始证据中心 →</a><a class="fp-btn fp-btn--ghost" href="/flagship">全部旗舰技术档案</a><a class="fp-btn fp-btn--ghost" href="#fp-specs">参数与来源</a><button class="fp-btn fp-btn--ghost" type="button" onclick="window.print()">打印 / 另存为 PDF</button><a class="fp-btn" href="/flagship/farawave-31mm/report.pdf">下载 PDF 报告 ↓</a></div>
  <div class="fp-mode" role="group" aria-label="阅读深度"><span>阅读深度</span><button type="button" data-depth="brief" aria-pressed="false">30 秒概览</button><button type="button" data-depth="study" aria-pressed="false">5 分钟研究</button><button type="button" data-depth="all" aria-pressed="true">20 分钟深度</button></div>
</div>
{_sections(data)}
</div>
{PRODUCT_JS}'''
    return layout(title=str(title) + " · 旗舰技术档案 · MedRadar", body=body, active="flagship", meta='<meta name="medradar-page" content="flagship-product">')

def index_html(q: str = "") -> str:
    from .pages import layout
    rows=_portfolio()
    focus=(q or "").strip()
    focusbox=""
    if focus and ("farawave" in focus.lower() or focus.lower() in ("m004pf41m401","00191506043148")):
        focusbox = '<div class="fp-focusbox"><b>FARAWAVE 型号辨识</b>：旗舰档案目标为 <b>FARAWAVE 1.0 31 mm</b>（REF <b>M004PF41M401</b>，UDI-DI <b>00191506043148</b>）。同家族的 35 mm（REF M004PF41M402）为另一型号，需单独核对；FARAWAVE NAV 是系统家族成员，不等同于本型号。 <a href="/flagship/farawave-31mm">进入 31 mm 完整技术档案 →</a></div>'
    cards=_index_cards(rows, focus)
    body=f'''<style>{PAGE_CSS}</style><div class="fp">
<div class="fp-index-head">
  <div class="fp-eyebrow">MedRadar Intelligence · Flagship Device Intelligence</div>
  <h1>旗舰技术档案</h1>
  <p class="fp-sub">围绕具体高端医疗器械，把监管身份、参数、工作原理、临床证据、专利、上市后安全与研发判断连成一条可追溯的证据链。优先发布完成核验的旗舰档案；其余产品在资料准备中明确标注，不用占位内容冒充满分档案。</p>
  <form class="fp-index-search" method="get" action="/flagship" role="search"><input type="search" name="q" value="{_e(focus)}" placeholder="搜索旗舰产品，例如 FARAWAVE / M004PF41M401 / 00191506043148" aria-label="搜索旗舰产品"><button type="submit">搜索旗舰档案</button></form>
</div>
{focusbox}
<div class="fp-index-grid">{cards}</div>
<div class="fp-focusbox" style="margin-bottom:28px"><b>阅读边界</b>：列表中“研究中/资料准备中”的产品只展示公开的初步身份与研究覆盖，不提供未完成产品页；完整档案以实际已发布页面为准。数据来源、证据等级和缺口在各档案与证据中心逐条标注。</div>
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
    return None

def register(router: Any) -> None:
    from fastapi import Query
    from fastapi.responses import HTMLResponse, RedirectResponse
    @router.get("/flagship", response_class=HTMLResponse)
    def flagship_index(q: str = Query("", max_length=120)) -> Any:
        return HTMLResponse(index_html(q=q))

    @router.get("/flagship/farawave-31mm", response_class=HTMLResponse)
    def farawave_page() -> Any:
        data = _load("FARAWAVE-01")
        if not isinstance(data, dict):
            from .pages import layout
            return HTMLResponse(layout(title="旗舰档案暂不可用 · MedRadar", body='<div class="gap"><b>旗舰档案数据暂时无法读取。</b> 请稍后重试或返回 <a href="/flagship">旗舰技术档案</a>。</div>', active="flagship"), status_code=503)
        return HTMLResponse(product_html(data))

    @router.get("/flagship/farawave-31mm/report.pdf")
    def farawave_report_pdf() -> Any:
        from fastapi.responses import FileResponse
        from fastapi import HTTPException
        here = Path(__file__).resolve()
        pdf = here.parents[2] / "docs/flagship-001/FARAWAVE-01/FARAWAVE-31mm-report.pdf"
        if not pdf.is_file():
            raise HTTPException(status_code=404, detail="report not found")
        return FileResponse(str(pdf), media_type="application/pdf", filename="FARAWAVE-31mm-report.pdf")

    @router.get("/flagship/{slug}", response_class=HTMLResponse)
    def flagship_other(slug: str) -> Any:
        if slug == "farawave-31mm":
            return farawave_page()
        from .pages import layout
        return HTMLResponse(layout(title="旗舰档案研究中 · MedRadar", body='<div class="fp" style="padding:34px;max-width:780px;margin:24px auto"><div class="fp-eyebrow">MedRadar Intelligence</div><h1>该旗舰档案仍在研究中</h1><p class="fp-sub">当前只公开完成质量门槛的 FARAWAVE 1.0 31 mm 旗舰档案；其余产品仍在资料核验与产品化阶段，不用未完成页面冒充满分档案。</p><p><a href="/flagship">查看旗舰案例中心 →</a> · <a href="/flagship/farawave-31mm">查看 FARAWAVE 31 mm 完整档案 →</a></p></div>', active="flagship"), status_code=404)
