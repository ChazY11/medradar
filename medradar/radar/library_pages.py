"""MedRadar Research 深度研究出版物页面（`/library`）。

与 `research_pages.py` 的自动研究记录不同，本模块只读发布流水线编译好的 `library_data/`：
- `manifest.json`：报告元数据、证据、局限、关联与 QC 状态；
- `reports/<id>.html`：无脚本预渲染正文；
- `assets/`、`pdf/`：图表与 PDF。

运行时不在请求路径解析 Markdown，也不执行报告里的任何 HTML 脚本；正文片段来自发布流水线。
"""

from __future__ import annotations

import html
import json
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

DEFAULT_ROOT = Path(__file__).resolve().parent / "library_data"
TRACK_LABELS = {
    "A": "生命信息与支持",
    "B": "心血管介入与电生理",
    "C": "外科器械与手术机器人",
    "D": "医学影像与精准诊断",
    "E": "企业战略与前沿医疗技术",
}
ASSET_TYPES = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".pdf": "application/pdf"}

def _esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)

def _root(root: str | Path | None = None) -> Path:
    return Path(root) if root else DEFAULT_ROOT

def load_manifest(root: str | Path | None = None) -> dict[str, Any]:
    path = _root(root) / "manifest.json"
    if not path.is_file():
        return {"schema": "medradar.research_library.v1", "reports": [], "missing": True}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"schema": "medradar.research_library.v1", "reports": [], "error": "manifest_unreadable"}
    if not isinstance(data, dict) or not isinstance(data.get("reports"), list):
        return {"schema": "medradar.research_library.v1", "reports": [], "error": "manifest_invalid"}
    return data

def _visible(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    return [r for r in manifest.get('reports', []) if isinstance(r, dict) and str(r.get('status') or 'published') != 'draft']

def _as_list(value: Any) -> list[str]:
    if not value: return []
    if isinstance(value, (list, tuple)): return [str(v) for v in value if str(v).strip()]
    return [str(value)]

def _year(report: dict[str, Any]) -> str:
    if report.get('year'): return str(report.get('year'))[:4]
    for key in ('published_at', 'evidence_cutoff', 'last_revised_at'):
        value = str(report.get(key) or '')
        if len(value) >= 4 and value[:4].isdigit(): return value[:4]
    return ''

def _haystack(report: dict[str, Any]) -> str:
    parts: list[str] = [str(report.get('id') or ''), str(report.get('title') or ''), str(report.get('summary') or ''), str(report.get('track') or ''), TRACK_LABELS.get(str(report.get('track') or ''), '')]
    for key in ('companies', 'technologies', 'products', 'regulatory_ids', 'trials', 'patents'):
        parts.extend(_as_list(report.get(key)))
    return ' '.join(parts).casefold()

def _sort_key(report: dict[str, Any]) -> tuple[str, str]:
    return (str(report.get('id') or ''),)

def _recent_key(report: dict[str, Any]) -> tuple:
    stamp = str(report.get('last_revised_at') or report.get('published_at') or report.get('evidence_cutoff') or '')
    return (stamp, str(report.get('id') or ''))

def filter_reports(manifest: dict[str, Any], *, q: str = '', track: str = '', company: str = '', tech: str = '', year: str = '', sort: str = 'recent') -> list[dict[str, Any]]:
    tokens = [t.casefold() for t in str(q or '').split() if t.strip()]
    rows = _visible(manifest)
    out: list[dict[str, Any]] = []
    for r in rows:
        hay = _haystack(r)
        if tokens and not all(t in hay for t in tokens): continue
        if track and str(r.get('track') or '') != track and TRACK_LABELS.get(str(r.get('track') or '')) != track: continue
        if company and company not in _as_list(r.get('companies')): continue
        if tech and tech not in _as_list(r.get('technologies')): continue
        if year and _year(r) != str(year): continue
        out.append(r)
    if sort == 'id':
        return sorted(out, key=_sort_key)
    if sort == 'track':
        return sorted(out, key=lambda r: (str(r.get('track') or ''), str(r.get('id') or '')))
    return sorted(out, key=_recent_key, reverse=True)

def facets(manifest: dict[str, Any]) -> dict[str, list[tuple[str, int]]]:
    rows = _visible(manifest)
    tracks: Counter = Counter()
    companies: Counter = Counter()
    techs: Counter = Counter()
    years: Counter = Counter()
    for r in rows:
        if r.get('track'): tracks[str(r['track'])] += 1
        for c in _as_list(r.get('companies')): companies[c] += 1
        for t in _as_list(r.get('technologies')): techs[t] += 1
        y = _year(r)
        if y: years[y] += 1
    return {
        'tracks': [(k, tracks[k]) for k in TRACK_LABELS if tracks[k]],
        'companies': companies.most_common(40),
        'technologies': techs.most_common(30),
        'years': sorted(years.items(), reverse=True),
    }

def _library_href(**params: Any) -> str:
    clean = {k: v for k, v in params.items() if str(v or '').strip()}
    return '/library' + ('?' + urlencode(clean) if clean else '')

def _option(value: str, label: str, selected: str) -> str:
    sel = ' selected' if value == selected else ''
    return f'<option value="{_esc(value)}"{sel}>{_esc(label)}</option>'

def _badge(report: dict[str, Any]) -> str:
    qc = report.get('qc') if isinstance(report.get('qc'), dict) else {}
    if qc.get('evidence_verified'):
        return '<span class="tag">已独立证据核验</span>'
    status = str(qc.get('structural') or '').lower()
    if status in ('pass', 'warn'):
        return '<span class="tag">结构 QA · ' + _esc(status.upper()) + '，证据待核验</span>'
    return '<span class="tag">待核验</span>'

def index_body(root: str | Path | None = None, *, q: str = '', track: str = '', company: str = '', tech: str = '', year: str = '', sort: str = 'recent') -> str:
    manifest = load_manifest(root)
    rows = _visible(manifest)
    head = ('<div class="library-head">'
            '<p class="small muted">MEDRADAR RESEARCH · 深度研究出版</p>'
            '<h1>MedRadar Research 研究中心</h1>'
            '<p class="lede">面向医疗器械研发、产品与战略决策者的深度研究报告：每份报告给出可追溯来源、证据边界、技术判断与研发启示。</p>'
            '</div>')
    if manifest.get('missing'):
        return head + '<p class="small muted">研究中心内容尚未编译：<code>library_data/manifest.json</code> 不存在。</p>'
    if manifest.get('error'):
        return head + '<p class="small muted">研究中心 manifest 无法读取（<code>' + _esc(manifest.get('error')) + '</code>）。</p>'
    if not rows:
        return head + '<p class="small muted">尚无已发布报告。报告需通过结构与证据验收后才会进入研究中心。</p>'
    matched = filter_reports(manifest, q=q, track=track, company=company, tech=tech, year=year, sort=sort)
    f = facets(manifest)
    active_filters = any(str(v or '').strip() for v in (q, track, company, tech, year))

    # summary strip
    latest = max((_year(r) for r in rows if _year(r)), default='—')
    head += ('<p class="small muted">已发布 <b>' + str(len(rows)) + '</b> 份深度研究报告 · 覆盖 <b>' + str(len(f['tracks'])) + '</b> 个方向 · 最新证据年份 ' + _esc(latest) + '</p>')
    # SHOWCASE-001: research tracks are one click away, and flagship reports are visible before the long list.
    if not active_filters:
        tabs = ['<a class="on" href="' + _esc(_library_href()) + '">全部 <span>' + str(len(rows)) + '</span></a>']
        for key, n in f['tracks']:
            tabs.append('<a href="' + _esc(_library_href(track=key)) + '">' + _esc(TRACK_LABELS.get(key, key)) + ' <span>' + str(n) + '</span></a>')
        head += '<nav class="library-tabs" aria-label="研究方向">' + ''.join(tabs) + '</nav>'
        by_id = {str(r.get('id') or ''): r for r in rows}
        featured = []
        for fid in ('D01', 'A01', 'B04', 'E01'):
            r = by_id.get(fid)
            if not r:
                continue
            summary = str(r.get('summary') or '')
            if len(summary) > 96:
                summary = summary[:96] + '…'
            featured.append('<a class="feature-card" href="/library/' + quote(fid, safe='') + '">'
                            '<span class="feature-kicker">' + _esc(fid) + ' · ' + _esc(TRACK_LABELS.get(str(r.get('track') or ''), '')) + '</span>'
                            '<b>' + _esc(r.get('title') or fid) + '</b>'
                            '<span class="feature-sum">' + _esc(summary) + '</span>'
                            '<span class="feature-go">阅读报告 →</span></a>')
        if featured:
            head += '<div class="library-featured"><div class="showcase-section-kicker">旗舰报告 · 从证据到决策</div><div class="feature-grid">' + ''.join(featured) + '</div></div>'

    # filter form: one GET form, zero JavaScript
    options_track = ''.join(_option(k, TRACK_LABELS[k] + '（' + str(n) + '）', track) for k, n in f['tracks'])
    options_company = ''.join(_option(c, c + '（' + str(n) + '）', company) for c, n in f['companies'])
    options_year = ''.join(_option(y, y + '（' + str(n) + '）', year) for y, n in f['years'])
    hidden_tech = ('<input type="hidden" name="tech" value="' + _esc(tech) + '">') if tech else ''
    form = ('<form class="search library-filters" method="get" action="/library">'
            '<input type="search" name="q" value="' + _esc(q) + '" placeholder="搜索标题、公司、技术、产品或 K/P 号" aria-label="搜索研究报告">'
            '<select name="track" aria-label="按方向筛选"><option value="">全部方向</option>' + options_track + '</select>'
            '<select name="company" aria-label="按企业筛选"><option value="">全部企业</option>' + options_company + '</select>'
            '<select name="year" aria-label="按年份筛选"><option value="">全部年份</option>' + options_year + '</select>'
            + hidden_tech + '<button type="submit">筛选</button></form>')
    result_line = '<p class="small muted">' + ('筛选后 ' if active_filters else '共 ') + '<b>' + str(len(matched)) + '</b> 份报告' + (' · <a href="/library">清除筛选</a>' if active_filters else '') + '</p>'
    if not matched:
        return head + form + result_line + '<p class="small muted">没有匹配的已发布报告。换一个关键词或清除筛选条件。</p>'

    items = ['<ol class="report-list">']
    for r in matched:
        rid = str(r.get('id') or '')
        href = '/library/' + quote(rid, safe='')
        track_label = TRACK_LABELS.get(str(r.get('track') or ''), str(r.get('track') or ''))
        chips = ['<span class="chip k">' + _esc(rid) + '</span>', '<span class="chip">' + _esc(track_label) + '</span>' ]
        if r.get('version'): chips.append('<span class="chip">v' + _esc(r.get('version')) + '</span>')
        meta = '证据截止 ' + _esc(r.get('evidence_cutoff') or '—')
        if r.get('published_at'): meta += ' · 发布 ' + _esc(r.get('published_at'))
        companies = '、'.join(_as_list(r.get('companies'))[:4])
        techs = '、'.join(_as_list(r.get('technologies'))[:4])
        extra = []
        if companies: extra.append('企业：' + _esc(companies))
        if techs: extra.append('技术：' + _esc(techs))
        if r.get('sources'): extra.append('来源 ' + str(len(r.get('sources') or [])) + ' 条')
        items.append('<li class="report-item" data-report-id="' + _esc(rid) + '">'
                     '<p class="report-meta">' + ''.join(chips) + '<span class="small muted">' + meta + '</span></p>'
                     '<h2 class="report-title"><a href="' + href + '">' + _esc(r.get('title') or rid) + '</a></h2>'
                     + ('<p class="report-summary">' + _esc(r.get('summary')) + '</p>' if r.get('summary') else '')
                     + ('<p class="small muted">' + ' · '.join(extra) + '</p>' if extra else '')
                     + '<p class="small">' + _badge(r) + '</p></li>')
    items.append('</ol>')
    return head + form + result_line + ''.join(items)

def _safe_rel(root: Path, rel: str) -> Path | None:
    text = str(rel or '').replace('\\', '/').strip()
    if not text or text.startswith('/') or ':' in text: return None
    parts = [p for p in text.split('/') if p not in ('', '.')]
    if not parts or any(p == '..' for p in parts): return None
    target = (root / Path(*parts)).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    return target if target.is_file() else None

def asset_path(root: str | Path | None = None, relpath: str = '') -> Path | None:
    target = _safe_rel(_root(root), relpath)
    if target is None: return None
    if target.suffix.lower() not in ASSET_TYPES: return None
    return target

def asset_media_type(path: str | Path) -> str:
    return ASSET_TYPES.get(Path(path).suffix.lower(), 'application/octet-stream')

def _link(url: str, label: str) -> str:
    raw = str(url or '').strip()
    if raw.startswith(('http://', 'https://')):
        return '<a href="' + _esc(raw) + '" rel="noopener noreferrer">' + _esc(label) + '</a>'
    return _esc(label)

def _source_table(sources: list[Any]) -> str:
    if not sources: return '<p class="small muted">本报告未附结构化来源表。</p>'
    rows = ['<table class="grid library-sources"><thead><tr><th>#</th><th>来源</th><th>机构</th><th>类型</th><th>日期</th><th>支持的结论</th></tr></thead><tbody>']
    for i, s in enumerate(sources, 1):
        if not isinstance(s, dict): continue
        title = str(s.get('title') or s.get('name') or '来源')
        url = str(s.get('url') or '')
        org = str(s.get('publisher') or s.get('issuer') or s.get('organization') or '')
        kind = str(s.get('source_type') or s.get('evidence_type') or s.get('origin') or '')
        date = str(s.get('published_at') or s.get('date') or s.get('accessed_at') or '')
        supports = str(s.get('supports') or s.get('note') or '')
        rows.append('<tr><td class="num">' + str(i) + '</td><td>' + _link(url, title) + '</td><td>' + _esc(org) + '</td><td>' + _esc(kind) + '</td><td class="small">' + _esc(date[:10]) + '</td><td class="small">' + _esc(supports[:160]) + '</td></tr>')
    rows.append('</tbody></table>')
    return ''.join(rows)

def report_body(root: str | Path | None = None, report_id: str = '') -> str | None:
    base = _root(root)
    manifest = load_manifest(base)
    wanted = str(report_id or '').strip()
    report = next((r for r in _visible(manifest) if str(r.get('id') or '') == wanted), None)
    if report is None: return None
    rid = str(report.get('id'))
    track_label = TRACK_LABELS.get(str(report.get('track') or ''), str(report.get('track') or ''))
    fragment = ''
    if report.get('html'):
        html_path = _safe_rel(base, str(report.get('html')))
        if html_path is not None:
            fragment = html_path.read_text(encoding='utf-8')
    if not fragment:
        fragment = '<p class="small muted">正文尚未编译。</p>'

    chips: list[str] = []
    for c in _as_list(report.get('companies')): chips.append('<span class="chip">' + _esc(c) + '</span>')
    for t in _as_list(report.get('technologies')): chips.append('<span class="chip">' + _esc(t) + '</span>')
    for reg in _as_list(report.get('regulatory_ids')):
        chips.append('<a class="chip k" href="/device?q=' + quote(reg, safe='') + '">' + _esc(reg) + '</a>')
    for nct in _as_list(report.get('trials')):
        chips.append('<a class="chip" href="https://clinicaltrials.gov/study/' + quote(nct, safe='') + '" rel="noopener noreferrer">' + _esc(nct) + '</a>')

    pdf_html = '<span class="small muted">PDF 待生成</span>'
    pdf_rel = str(report.get('pdf') or '')
    pdf_path = _safe_rel(base, pdf_rel) if pdf_rel else None
    if pdf_path is not None:
        pdf_url = '/library/assets/' + quote(pdf_rel.replace('\\', '/'), safe='/')
        pdf_html = '<a href="' + _esc(pdf_url) + '">阅读 PDF</a> · <a href="' + _esc(pdf_url) + '" download>下载 PDF</a>'

    meta_bits = ['报告版本 v' + _esc(report.get('version') or '—'), '证据截止 ' + _esc(report.get('evidence_cutoff') or '—')]
    if report.get('last_revised_at'): meta_bits.append('最后修订 ' + _esc(report.get('last_revised_at')))
    if report.get('han_chars'): meta_bits.append(format(int(report.get('han_chars')), ',') + ' 汉字')
    if report.get('reading_minutes'): meta_bits.append('约 ' + str(report.get('reading_minutes')) + ' 分钟')

    toc = [t for t in (report.get('toc') or []) if isinstance(t, dict) and t.get('id')]
    toc_html = ''
    if toc:
        lis = ''.join('<li class="toc-l' + str(int(t.get('level') or 2)) + '"><a href="#' + _esc(t.get('id')) + '">' + _esc(t.get('title') or '') + '</a></li>' for t in toc)
        toc_html = '<nav class="library-toc" aria-label="报告目录"><h2>目录</h2><ol>' + lis + '</ol><p class="small"><a href="#evidence">来源与证据</a></p><p class="small"><a href="#limitations">研究局限</a></p></nav>'

    limitations = _as_list(report.get('limitations'))
    lim_html = '<section class="library-limitations" id="limitations"><h2>研究局限与证据边界</h2>' + ('<ul>' + ''.join('<li>' + _esc(x) + '</li>' for x in limitations) + '</ul>' if limitations else '<p class="small muted">本报告未单列局限条目；请结合各节证据边界阅读。</p>') + '</section>'
    evidence_html = '<section class="library-evidence" id="evidence"><h2>来源与证据</h2>' + _source_table(report.get('sources') or []) + '<p class="small">' + _badge(report) + ' · 来源链接指向原始公开文件或机构页面；MedRadar 站内记录仅作线索。</p></section>'

    related = []
    for rel in _as_list(report.get('related')):
        other = next((r for r in _visible(manifest) if str(r.get('id') or '') == rel), None)
        if other is not None:
            related.append('<li><a href="/library/' + quote(str(other.get('id')), safe='') + '">' + _esc(other.get('title') or other.get('id')) + '</a></li>')
    rel_html = ('<section class="library-related"><h2>关联研究</h2><ul>' + ''.join(related) + '</ul></section>') if related else ''

    head_bits = ['<p class="small muted"><a href="/library">← 研究中心</a> · ' + _esc(rid) + ' · ' + _esc(track_label) + '</p>',
                 '<h1>' + _esc(report.get('title') or rid) + '</h1>',
                 ('<p class="lede">' + _esc(report.get('summary')) + '</p>' if report.get('summary') else ''),
                 ('<div class="chips">' + ''.join(chips) + '</div>' if chips else ''),
                 '<p class="small muted">' + ' · '.join(meta_bits) + '</p>',
                 '<p class="report-actions">' + pdf_html + '</p>']
    body = ('<article class="library-report">'
            + '<header class="report-head">' + ''.join(head_bits) + '</header>'
            + '<div class="library-layout"><aside class="library-side">' + toc_html + '</aside>'
            + '<div class="library-content"><div class="library-prose">' + fragment + '</div>' + evidence_html + rel_html + lim_html + '</div></div></article>')
    return body
