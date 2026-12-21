"""MedRadar Research publication pages (``/library``).

The compiled corpus is read-only. This module adds editorial discovery and
long-form reading affordances without changing report claims, QC state, sources,
HTML fragments, PDF files, global navigation or the host theme.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

from .library_experience import LIBRARY_CSS, LIBRARY_JS

DEFAULT_ROOT = Path(__file__).resolve().parent / "library_data"
TRACK_LABELS = {
    "A": "生命信息与支持",
    "B": "心血管介入与电生理",
    "C": "外科器械与手术机器人",
    "D": "医学影像与精准诊断",
    "E": "企业战略与前沿医疗技术",
}
TRACK_DESCRIPTIONS = {
    "A": "监护、麻醉、血氧、智慧病房与院前复苏的系统和工程边界。",
    "B": "电生理、结构心、冠脉介入与血管内影像的技术和临床证据。",
    "C": "外科能量、吻合、手术机器人与数字化手术室。",
    "D": "超声、磁共振、CT、体外诊断与影像 AI 的平台演进。",
    "E": "并购、平台战略、AI 投资、专利人才与中国企业研发优先级。",
}
FEATURED_IDS = ("E10", "E01", "B01", "D01")
ASSET_TYPES = {
    ".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg", ".webp": "image/webp", ".pdf": "application/pdf",
}
FLAG_LABELS = {
    "rebuilt_by_hermes": "正文经 HERMES 补研重建",
    "claim_spotcheck_pending": "论断抽查待完成",
    "source_link_check_pending": "来源链接检查待完成",
    "missing_method": "方法字段缺失",
}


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
    return [r for r in manifest.get("reports", []) if isinstance(r, dict) and str(r.get("status") or "published") != "draft"]


def _as_list(value: Any) -> list[str]:
    if not value:
        return []
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value if str(v).strip()]
    return [str(value)]


def _year(report: dict[str, Any]) -> str:
    if report.get("year"):
        return str(report.get("year"))[:4]
    for key in ("published_at", "evidence_cutoff", "last_revised_at"):
        value = str(report.get(key) or "")
        if len(value) >= 4 and value[:4].isdigit():
            return value[:4]
    return ""


def _haystack(report: dict[str, Any]) -> str:
    parts: list[str] = [
        str(report.get("id") or ""), str(report.get("title") or ""),
        str(report.get("summary") or ""), str(report.get("track") or ""),
        TRACK_LABELS.get(str(report.get("track") or ""), ""),
    ]
    for key in ("companies", "technologies", "products", "regulatory_ids", "trials", "patents"):
        parts.extend(_as_list(report.get(key)))
    return " ".join(parts).casefold()


def _sort_key(report: dict[str, Any]) -> tuple[str, str]:
    return (str(report.get("id") or ""),)


def _recent_key(report: dict[str, Any]) -> tuple[str, str]:
    stamp = str(report.get("last_revised_at") or report.get("published_at") or report.get("evidence_cutoff") or "")
    return (stamp, str(report.get("id") or ""))


def filter_reports(
    manifest: dict[str, Any], *, q: str = "", track: str = "", company: str = "",
    tech: str = "", year: str = "", sort: str = "recent",
) -> list[dict[str, Any]]:
    tokens = [t.casefold() for t in str(q or "").split() if t.strip()]
    out: list[dict[str, Any]] = []
    for report in _visible(manifest):
        hay = _haystack(report)
        if tokens and not all(t in hay for t in tokens):
            continue
        if track and str(report.get("track") or "") != track and TRACK_LABELS.get(str(report.get("track") or "")) != track:
            continue
        if company and company not in _as_list(report.get("companies")):
            continue
        if tech and tech not in _as_list(report.get("technologies")):
            continue
        if year and _year(report) != str(year):
            continue
        out.append(report)
    if sort == "id":
        return sorted(out, key=_sort_key)
    if sort == "track":
        return sorted(out, key=lambda r: (str(r.get("track") or ""), str(r.get("id") or "")))
    return sorted(out, key=_recent_key, reverse=True)


def facets(manifest: dict[str, Any]) -> dict[str, list[tuple[str, int]]]:
    tracks: Counter[str] = Counter()
    companies: Counter[str] = Counter()
    techs: Counter[str] = Counter()
    years: Counter[str] = Counter()
    for report in _visible(manifest):
        if report.get("track"):
            tracks[str(report["track"])] += 1
        for company in _as_list(report.get("companies")):
            companies[company] += 1
        for tech in _as_list(report.get("technologies")):
            techs[tech] += 1
        year = _year(report)
        if year:
            years[year] += 1
    return {
        "tracks": [(key, tracks[key]) for key in TRACK_LABELS if tracks[key]],
        "companies": companies.most_common(40),
        "technologies": techs.most_common(30),
        "years": sorted(years.items(), reverse=True),
    }


def _library_href(**params: Any) -> str:
    clean = {key: value for key, value in params.items() if str(value or "").strip()}
    return "/library" + ("?" + urlencode(clean) if clean else "")


def _option(value: str, label: str, selected: str) -> str:
    return f'<option value="{_esc(value)}"{" selected" if value == selected else ""}>{_esc(label)}</option>'


def _qc(report: dict[str, Any]) -> dict[str, Any]:
    return report.get("qc") if isinstance(report.get("qc"), dict) else {}


def _badge(report: dict[str, Any]) -> str:
    qc = _qc(report)
    if qc.get("evidence_verified"):
        return '<span class="mr-library__quality tag" data-quality="verified">已独立证据核验</span>'
    status = str(qc.get("structural") or "").lower()
    if status in ("pass", "warn"):
        return '<span class="mr-library__quality tag" data-quality="pending">结构 QA · ' + _esc(status.upper()) + " · 证据待核验</span>"
    return '<span class="mr-library__quality tag" data-quality="pending">待核验</span>'


def _safe_rel(root: Path, rel: str) -> Path | None:
    text = str(rel or "").replace("\\", "/").strip()
    if not text or text.startswith("/") or ":" in text:
        return None
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return None
    target = (root / Path(*parts)).resolve()
    try:
        target.relative_to(root.resolve())
    except ValueError:
        return None
    return target if target.is_file() else None


def asset_path(root: str | Path | None = None, relpath: str = "") -> Path | None:
    target = _safe_rel(_root(root), relpath)
    if target is None or target.suffix.lower() not in ASSET_TYPES:
        return None
    return target


def asset_media_type(path: str | Path) -> str:
    return ASSET_TYPES.get(Path(path).suffix.lower(), "application/octet-stream")


def _pdf_details(base: Path, report: dict[str, Any]) -> tuple[str, str] | None:
    rel = str(report.get("pdf") or "")
    if not rel or _safe_rel(base, rel) is None:
        return None
    url = "/library/assets/" + quote(rel.replace("\\", "/"), safe="/")
    filename = "MedRadar_" + str(report.get("id") or "Research") + "_Research.pdf"
    return url, filename


def _pdf_link(base: Path, report: dict[str, Any], label: str = "PDF", download: bool = False) -> str:
    details = _pdf_details(base, report)
    if details is None:
        return ""
    url, filename = details
    attr = ' download="' + _esc(filename) + '"' if download else ""
    return '<a href="' + _esc(url) + '"' + attr + '>' + _esc(label) + "</a>"


def _report_meta(report: dict[str, Any]) -> str:
    minutes = str(report.get("reading_minutes") or "—")
    return "约 " + _esc(minutes) + " 分钟 · 证据截止 " + _esc(report.get("evidence_cutoff") or "—")


def _contributors(report: dict[str, Any]) -> list[str]:
    provenance = report.get("provenance") if isinstance(report.get("provenance"), dict) else {}
    return _as_list(provenance.get("contributors"))


def _page_open(kind: str, element_id: str = "") -> str:
    id_attr = ' id="' + _esc(element_id) + '"' if element_id else ""
    return '<div class="mr-library mr-library--' + kind + '"' + id_attr + '><style>' + LIBRARY_CSS + "</style>"


def _utility(label: str) -> str:
    return ('<div class="mr-library__shell"><a class="mr-library__skip" href="#mr-library-content">跳至研究内容</a>'
            '<nav class="mr-library__utility" aria-label="研究中心导航"><a href="/library">MedRadar Research / 研究中心</a>'
            '<span class="mr-library__utility-meta">' + _esc(label) + "</span></nav></div>")


def _method_section() -> str:
    items = [
        ("原始事实", "以来源表中的监管文件、企业披露、论文及其他公开记录为准，原始链接在新窗口打开。"),
        ("研究团队分析", "正文中的比较、工程解释与研发启示属于研究分析，不等同于原始来源的直接陈述。"),
        ("推断", "凡需超出公开记录才能成立的判断，应结合文内限定语阅读，不把可能性写成既成事实。"),
        ("尚待核实", "结构 QA 不等于证据核验；各报告保留论断抽查、来源检查等真实待办状态。"),
        ("证据缺口", "报告末尾列出未公开信息、样本边界和后续验证需求；缺口不会被视觉出版包装消除。"),
    ]
    return ('<section class="mr-library__section" id="research-method"><div class="mr-library__shell">'
            '<div class="mr-library__section-head"><h2 class="mr-library__section-title">研究方法及证据说明</h2>'
            '<p class="mr-library__section-note">先确认记录，再阅读分析，最后检查边界。研究中心不将待核验成果标记为全面同行评审。</p></div>'
            '<div class="mr-library__method-grid">' + "".join('<div><h3>' + _esc(title) + "</h3><p>" + _esc(text) + "</p></div>" for title, text in items) +
            '</div><p class="mr-library__method-note">研究正文由发布流水线预渲染；网页只组织发现、阅读与追溯，不在请求时改写结论或生成新引用。</p></div></section>')


def _report_item(base: Path, report: dict[str, Any], show_summary: bool) -> str:
    rid = str(report.get("id") or "")
    href = "/library/" + quote(rid, safe="")
    companies = "、".join(_as_list(report.get("companies"))[:3])
    technologies = "、".join(_as_list(report.get("technologies"))[:3])
    detail = " · ".join(part for part in (companies, technologies) if part)
    summary = '<p class="report-summary">' + _esc(report.get("summary")) + "</p>" if show_summary and report.get("summary") else ""
    pdf = _pdf_link(base, report, "PDF", download=True)
    return (
        '<li class="report-item" data-report-id="' + _esc(rid) + '">'
        '<span class="mr-library__id">' + _esc(rid) + "</span>"
        '<div><h4 class="report-title"><a href="' + href + '">' + _esc(report.get("title") or rid) + "</a></h4>"
        + summary + '<p class="mr-library__meta">' + _esc(detail) + "</p></div>"
        '<div class="report-actions"><p class="mr-library__meta">' + _report_meta(report) + "</p>"
        '<p class="mr-library__meta">' + _badge(report) + "</p><p>" + pdf + "</p></div></li>"
    )


def _filter_form(f: dict[str, list[tuple[str, int]]], *, q: str, track: str, company: str, tech: str, year: str, sort: str) -> str:
    options_track = "".join(_option(key, TRACK_LABELS[key] + "（" + str(number) + "）", track) for key, number in f["tracks"])
    options_company = "".join(_option(value, value + "（" + str(number) + "）", company) for value, number in f["companies"])
    options_year = "".join(_option(value, value + "（" + str(number) + "）", year) for value, number in f["years"])
    options_sort = "".join([
        _option("recent", "最近修订", sort), _option("id", "报告编号", sort), _option("track", "技术方向", sort),
    ])
    hidden_tech = '<input type="hidden" name="tech" value="' + _esc(tech) + '">' if tech else ""
    company_links = "".join(
        '<a href="' + _esc(_library_href(company=value)) + '">' + _esc(value) + "<span>" + str(number) + "</span></a>"
        for value, number in f["companies"][:10]
    )
    return (
        '<section class="mr-library__section" id="discover"><div class="mr-library__shell">'
        '<div class="mr-library__section-head"><h2 class="mr-library__section-title">找到你的研究问题</h2>'
        '<p class="mr-library__section-note">企业筛选、技术方向与关键词可组合使用；所有筛选均可无 JavaScript 运行。</p></div>'
        '<div class="mr-library__discovery"><div><form class="search library-filters mr-library__filters" method="get" action="/library">'
        '<input type="search" name="q" value="' + _esc(q) + '" placeholder="搜索标题、企业、技术、产品或 K/P 号" aria-label="搜索研究报告">'
        '<select name="track" aria-label="按技术方向筛选"><option value="">全部技术方向</option>' + options_track + "</select>"
        '<select name="company" aria-label="按企业筛选"><option value="">全部企业</option>' + options_company + "</select>"
        '<select name="year" aria-label="按研究年份筛选"><option value="">全部年份</option>' + options_year + "</select>"
        '<select class="mr-library__sort" name="sort" aria-label="报告排序">' + options_sort + "</select>"
        + hidden_tech + '<button class="mr-library__button" type="submit">筛选研究</button></form></div>'
        '<aside class="mr-library__facets"><h3>企业筛选 · 高频研究对象</h3><div class="mr-library__facet-links">' + company_links +
        "</div></aside></div></div></section>"
    )


def _index_hero(rows: list[dict[str, Any]], f: dict[str, list[tuple[str, int]]]) -> str:
    by_id = {str(report.get("id")): report for report in rows}
    featured = by_id.get(FEATURED_IDS[0]) or rows[0]
    supporting = [by_id[rid] for rid in FEATURED_IDS[1:] if rid in by_id]
    rid = str(featured.get("id"))
    latest = max((str(r.get("evidence_cutoff") or "") for r in rows), default="—")
    stats = [
        (str(len(rows)), "已发布深度研究"),
        (str(len(f["tracks"])), "技术方向"),
        (str(len(f["companies"])), "企业研究对象"),
        (latest[:10], "最新证据截止"),
    ]
    support_html = "".join(
        '<li><span class="mr-library__id">' + _esc(report.get("id")) + '</span><a href="/library/'
        + quote(str(report.get("id")), safe="") + '">' + _esc(report.get("title")) + "</a></li>"
        for report in supporting
    )
    return (
        _page_open("index") + _utility("INDEPENDENT RESEARCH · EVIDENCE FIRST")
        + '<main id="mr-library-content"><section class="mr-library__shell mr-library__index-hero">'
        '<div><p class="mr-library__eyebrow">MEDRADAR RESEARCH · 深度研究出版</p>'
        '<h1 class="mr-library__display">MedRadar Research<br>研究中心</h1>'
        '<p class="mr-library__lede">面向医疗器械研发、产品与战略决策者的研究出版。沿着技术架构、监管记录、临床证据与产业化路径，阅读每一个判断及其边界。</p>'
        '<ul class="mr-library__stats" aria-label="已发布研究统计">'
        + "".join("<li><strong>" + _esc(value) + "</strong>" + _esc(label) + "</li>" for value, label in stats)
        + '</ul><p class="mr-library__meta">已发布 <b>' + str(len(rows)) + "</b> 份深度研究报告 · 最新证据年份 " + _esc(latest[:4] or "—") + "</p></div>"
        '<article class="mr-library__flagship"><p class="mr-library__eyebrow">旗舰研究专题 · 下一代平台与研发优先级</p>'
        '<h2><a href="/library/' + quote(rid, safe="") + '">' + _esc(featured.get("title") or rid) + "</a></h2>"
        '<p class="mr-library__flagship-summary">' + _esc(featured.get("summary")) + '</p>'
        '<a class="mr-library__button" href="/library/' + quote(rid, safe="") + '">阅读旗舰报告</a>'
        '<p class="mr-library__meta">' + _report_meta(featured) + "</p>"
        '<ul class="mr-library__supporting">' + support_html + "</ul></article></section>"
    )


def _recent_section(base: Path, rows: list[dict[str, Any]]) -> str:
    recent = sorted(rows, key=_recent_key, reverse=True)[:6]
    items = []
    for report in recent:
        rid = str(report.get("id") or "")
        items.append(
            '<li class="mr-library__recent-item"><span class="mr-library__id">' + _esc(rid) + '</span><div>'
            '<h3><a href="/library/' + quote(rid, safe="") + '">' + _esc(report.get("title") or rid) + "</a></h3>"
            '<p class="mr-library__meta">' + _esc(TRACK_LABELS.get(str(report.get("track") or ""), "")) + " · " + _report_meta(report) + "</p>"
            '<p class="mr-library__meta">发布 ' + _esc(report.get("published_at") or "—") + " · 修订 " + _esc(report.get("last_revised_at") or "—") + "</p>"
            '<a class="mr-library__report-link" href="/library/' + quote(rid, safe="") + '">阅读研究</a> · '
            + (_pdf_link(base, report, "阅读 PDF") or '<span class="mr-library__meta">PDF 待生成</span>') + "</div></li>"
        )
    return ('<section class="mr-library__section"><div class="mr-library__shell">'
            '<div class="mr-library__section-head"><h2 class="mr-library__section-title">近期发布</h2>'
            '<p class="mr-library__section-note">按修订时间、发布时间与报告编号确定性排序；研究日期与证据截止日期分别呈现。</p></div>'
            '<ol class="mr-library__recent">' + "".join(items) + "</ol></div></section>")


def _directory_section(base: Path, matched: list[dict[str, Any]], f: dict[str, list[tuple[str, int]]], active_filters: bool) -> str:
    nav = "".join(
        '<a href="' + _esc(_library_href(track=key)) + '"><strong>' + _esc(TRACK_LABELS[key]) + '</strong><span>'
        + str(number) + " 份报告<br>" + _esc(TRACK_DESCRIPTIONS[key]) + "</span></a>"
        for key, number in f["tracks"]
    )
    groups: list[str] = []
    for track in TRACK_LABELS:
        reports = [report for report in matched if str(report.get("track") or "") == track]
        if not reports:
            continue
        items = "".join(_report_item(base, report, active_filters) for report in reports)
        groups.append(
            '<section class="mr-library__track-group" data-track-group="' + _esc(track) + '">'
            '<div><p class="mr-library__eyebrow">TRACK ' + _esc(track) + " · " + str(len(reports)) + ' REPORTS</p>'
            '<h3>' + _esc(TRACK_LABELS[track]) + '</h3><p class="mr-library__track-description">' + _esc(TRACK_DESCRIPTIONS[track]) + "</p></div>"
            '<ol class="report-list mr-library__report-list">' + items + "</ol></section>"
        )
    return ('<section class="mr-library__section" id="all-research"><div class="mr-library__shell">'
            '<div class="mr-library__section-head"><h2 class="mr-library__section-title">研究目录</h2>'
            '<p class="mr-library__section-note">按技术方向分卷，完整保留全部已发布研究。筛选时显示摘要，便于快速比较检索结果。</p></div>'
            '<nav class="mr-library__track-nav" aria-label="按技术方向浏览">' + nav + "</nav>" + "".join(groups) + "</div></section>")


def index_body(
    root: str | Path | None = None, *, q: str = "", track: str = "", company: str = "",
    tech: str = "", year: str = "", sort: str = "recent",
) -> str:
    base = _root(root)
    manifest = load_manifest(base)
    rows = _visible(manifest)
    if manifest.get("missing"):
        return _page_open("index") + _utility("RESEARCH CENTER") + '<main class="mr-library__shell mr-library__section" id="mr-library-content"><h1>MedRadar Research 研究中心</h1><p>研究中心内容尚未编译：<code>library_data/manifest.json</code> 不存在。</p></main></div>'
    if manifest.get("error"):
        return _page_open("index") + _utility("RESEARCH CENTER") + '<main class="mr-library__shell mr-library__section" id="mr-library-content"><h1>MedRadar Research 研究中心</h1><p>研究中心 manifest 无法读取（<code>' + _esc(manifest.get("error")) + "</code>）。</p></main></div>"
    if not rows:
        return _page_open("index") + _utility("RESEARCH CENTER") + '<main class="mr-library__shell mr-library__section" id="mr-library-content"><h1>MedRadar Research 研究中心</h1><p>尚无已发布报告。报告需通过结构与证据验收后才会进入研究中心。</p></main></div>'

    matched = filter_reports(manifest, q=q, track=track, company=company, tech=tech, year=year, sort=sort)
    f = facets(manifest)
    active_filters = any(str(value or "").strip() for value in (q, track, company, tech, year))
    if active_filters:
        page = (_page_open("index") + _utility("FILTERED RESEARCH · EVIDENCE FIRST")
                + '<main id="mr-library-content"><section class="mr-library__shell mr-library__index-hero">'
                '<div><p class="mr-library__eyebrow">MEDRADAR RESEARCH · 研究检索</p>'
                '<h1 class="mr-library__display">筛选研究</h1>'
                '<p class="mr-library__lede">仅展示符合当前关键词与筛选条件的已发布报告；专题推荐与近期发布在检索视图中收起。</p></div></section>')
    else:
        page = _index_hero(rows, f)
    page += _filter_form(f, q=q, track=track, company=company, tech=tech, year=year, sort=sort)
    result = ('筛选后 ' if active_filters else "共 ") + "<b>" + str(len(matched)) + "</b> 份报告"
    if active_filters:
        result += ' · <a href="/library">清除筛选</a>'
    page += '<div class="mr-library__shell"><p class="mr-library__result-line" role="status">' + result + "</p></div>"
    if not matched:
        page += '<div class="mr-library__shell mr-library__section"><p>没有匹配的已发布报告。换一个关键词或清除筛选条件。</p></div>'
    else:
        if not active_filters:
            page += _recent_section(base, rows)
        page += _directory_section(base, matched, f, active_filters)
    page += _method_section()
    page += '<footer class="mr-library__shell mr-library__footer"><span>MedRadar Research · 公开证据、明确边界、可追溯研究</span><a href="#mr-library-content">返回顶部 ↑</a></footer></main></div>'
    return page


def _link(url: str, label: str) -> str:
    raw = str(url or "").strip()
    if raw.startswith(("http://", "https://")):
        return ('<a href="' + _esc(raw) + '" target="_blank" rel="noopener noreferrer">'
                + _esc(label) + '<span class="mr-library__id" aria-hidden="true"> ↗</span></a>')
    return _esc(label)


def _wrap_table(table_html: str) -> str:
    return '<div class="mr-library__table-wrap" role="region" aria-label="数据表格，可横向滚动" tabindex="0">' + table_html + "</div>"


_SOURCE_KIND_LABELS = {
    "fda_510k": "FDA 510(k) 注册", "fda_pma": "FDA PMA 批准", "fda_recall": "FDA 召回",
    "ifu": "使用说明书（IFU）", "fda_ifu": "FDA 使用说明书", "openfda_udi": "FDA UDI", "openfda_maude": "FDA MAUDE",
    "vendor_technical": "厂商技术资料", "vendor_release": "厂商发布", "vendor_product_page": "厂商产品页",
    "official_product_page": "官方产品页", "pubmed": "PubMed 论文", "doi": "DOI 论文", "patent": "专利",
    "web": "网页", "news": "新闻", "press_release": "新闻稿", "conference": "学术会议",
    "government": "政府 / 监管文件", "clinical_trial": "临床试验",
}


def _source_kind_label(kind: Any) -> str:
    s = str(kind or "").strip()
    if not s:
        return "未标注"
    if s.lower() in _SOURCE_KIND_LABELS:
        return _SOURCE_KIND_LABELS[s.lower()]
    if all(c.isascii() and (c.isalnum() or c in "_-/") for c in s) and any(c.isalpha() for c in s):
        return "参考资料"
    return s


def _source_table(sources: list[Any]) -> str:
    if not sources:
        return '<p class="mr-library__meta">本报告未附结构化来源表。</p>'
    rows = ['<table class="grid library-sources"><thead><tr><th>#</th><th>来源</th><th>机构</th><th>类型</th><th>日期</th><th>支持的结论</th></tr></thead><tbody>']
    for index, source in enumerate(sources, 1):
        if not isinstance(source, dict):
            continue
        title = str(source.get("title") or source.get("name") or "来源")
        url = str(source.get("url") or "")
        org = str(source.get("publisher") or source.get("issuer") or source.get("organization") or "")
        kind = str(source.get("source_type") or source.get("evidence_type") or source.get("origin") or "")
        kind_label = _source_kind_label(kind)
        date = str(source.get("published_at") or source.get("date") or source.get("accessed_at") or "")
        supports = str(source.get("supports") or source.get("note") or "")
        rows.append(
            '<tr><td class="num">' + str(index) + "</td><td>" + _link(url, title) + "</td><td>" + _esc(org)
            + "</td><td>" + _esc(kind_label) + '</td><td class="small">' + _esc(date[:10]) + '</td><td class="small">'
            + _esc(supports[:160]) + "</td></tr>"
        )
    rows.append("</tbody></table>")
    return _wrap_table("".join(rows))


def _prepare_fragment(fragment: str) -> str:
    """Add reading semantics while preserving the compiled fragment's claims."""
    def figure(match: re.Match[str]) -> str:
        image = match.group(1)
        src = re.search(r'\bsrc="([^"]+)"', image)
        alt = re.search(r'\balt="([^"]*)"', image)
        if not src:
            return match.group(0)
        alt_text = alt.group(1) if alt else "研究图表"
        if "loading=" not in image:
            image = image.replace("<img", '<img loading="lazy" decoding="async"', 1)
        return ('<figure class="mr-library__figure"><a href="' + src.group(1) + '" data-image-zoom>'
                + image + '</a><figcaption>' + alt_text + " · 点击图表可在本页放大；无 JavaScript 时打开原图。</figcaption></figure>")

    removed_generated = []
    def _drop_generated_img(match):
        tag = match.group(0)
        src = re.search(r'src="([^"]+)"', tag)
        if src and "/library/assets/" in src.group(1):
            removed_generated.append(src.group(1))
            return ""
        return tag
    fragment = re.sub(r"<img\b[^>]*>", _drop_generated_img, fragment, flags=re.IGNORECASE)
    fragment = re.sub(r"<p>\s*</p>", "", fragment, flags=re.IGNORECASE)
    prepared = re.sub(r"<p>\s*(<img\b[^>]*>)\s*</p>", figure, fragment, flags=re.IGNORECASE)
    prepared = re.sub(r"<table\b[^>]*>.*?</table>", lambda m: _wrap_table(m.group(0)), prepared, flags=re.IGNORECASE | re.DOTALL)

    def external_target(match: re.Match[str]) -> str:
        tag = match.group(0)
        if "target=" in tag:
            return tag
        return tag[:-1] + ' target="_blank">'

    prepared = re.sub(r'<a\b[^>]*href="https?://[^>]*>', external_target, prepared, flags=re.IGNORECASE)
    prepared = re.sub(
        r'<(h[23])\b(?![^>]*tabindex=)([^>]*\bid="[^"]+"[^>]*)>',
        lambda m: "<" + m.group(1) + m.group(2) + ' tabindex="-1">',
        prepared,
        flags=re.IGNORECASE,
    )
    if removed_generated:
        prepared = '<p class="mr-library__figure-note">本报告中的自绘图/生成图已按 Founder 指令下线，待替换为可核验的真实产品原图与监管原始图片。</p>' + prepared
    return prepared


def _takeaways(fragment: str) -> str:
    sections = re.findall(r'<h2\b[^>]*id="([^"]+)"[^>]*>(.*?)</h2>(.*?)(?=<h2\b|\Z)', fragment, flags=re.IGNORECASE | re.DOTALL)
    chosen = next((section for section in sections if "摘要" in html.unescape(re.sub("<[^>]+>", "", section[1]))), None)
    if chosen is None:
        chosen = next((section for section in sections if "结论" in html.unescape(re.sub("<[^>]+>", "", section[1]))), None)
    if chosen is None:
        return ""
    paragraphs = re.findall(r"<p\b[^>]*>.*?</p>", chosen[2], flags=re.IGNORECASE | re.DOTALL)[:2]
    if not paragraphs:
        return ""
    return ('<section class="mr-library__takeaways" aria-labelledby="mr-takeaways"><h2 id="mr-takeaways">核心结论</h2>'
            '<p class="mr-library__takeaways-note">正文原文摘录 · 未作二次概括</p>' + "".join(paragraphs)
            + '<a class="mr-library__report-link" href="#' + _esc(chosen[0]) + '">继续阅读完整章节 →</a></section>')


def _toc_list(report: dict[str, Any]) -> str:
    toc = [item for item in (report.get("toc") or []) if isinstance(item, dict) and item.get("id")]
    items = []
    for item in toc:
        try:
            level = min(3, max(2, int(item.get("level") or 2)))
        except (TypeError, ValueError):
            level = 2
        items.append(
            '<li class="toc-l' + str(level) + '"><a class="mr-library__toc-link" href="#' + _esc(item.get("id")) + '">'
            + _esc(item.get("title") or "") + "</a></li>"
        )
    items.extend([
        '<li class="toc-l2"><a class="mr-library__toc-link" href="#evidence">来源与证据</a></li>',
        '<li class="toc-l2"><a class="mr-library__toc-link" href="#limitations">研究局限</a></li>',
    ])
    return '<ol class="mr-library__toc-list">' + "".join(items) + "</ol>"


def _quality_panel(report: dict[str, Any]) -> str:
    qc = _qc(report)
    flags = _as_list(qc.get("flags"))
    flag_html = "".join(
        '<li><span>' + _esc(FLAG_LABELS.get(flag, "待处理质量标记")) + '</span><br><code>' + _esc(flag) + "</code></li>"
        for flag in flags
    )
    if not flag_html:
        flag_html = "<li><span>未附额外质量标记</span></li>"
    return (
        '<div class="mr-library__quality-panel">' + _badge(report)
        + "<p>此状态描述结构与证据流程，不代表研究已完成独立审稿。研究局限与待核实项在正文中继续保留。</p>"
        '<ul class="mr-library__flags">' + flag_html + "</ul></div>"
    )


def _publication_meta(report: dict[str, Any]) -> str:
    contributors = _contributors(report)
    contributor_text = " / ".join(contributors) if contributors else "manifest 未标注"
    values = [
        ("研究与编制", contributor_text, "mr-library__contributors"),
        ("发布时间", str(report.get("published_at") or "—"), ""),
        ("修订时间", str(report.get("last_revised_at") or "—"), ""),
        ("证据截止", str(report.get("evidence_cutoff") or "—"), ""),
        ("阅读时长", "约 " + str(report.get("reading_minutes") or "—") + " 分钟", ""),
        ("报告版本", "v" + str(report.get("version") or "—"), ""),
    ]
    return '<dl class="mr-library__publication-meta">' + "".join(
        "<div><dt>" + _esc(label) + '</dt><dd class="' + css_class + '">' + _esc(value) + "</dd></div>"
        for label, value, css_class in values
    ) + "</dl>"


def _report_tags(report: dict[str, Any]) -> str:
    chips: list[str] = []
    for company in _as_list(report.get("companies")):
        chips.append('<span class="chip">企业 · ' + _esc(company) + "</span>")
    for product in _as_list(report.get("products")):
        chips.append('<span class="chip">产品 · ' + _esc(product) + "</span>")
    for tech in _as_list(report.get("technologies")):
        chips.append('<span class="chip">技术 · ' + _esc(tech) + "</span>")
    for reg in _as_list(report.get("regulatory_ids")):
        chips.append('<a class="chip k" href="/device?q=' + quote(reg, safe="") + '">' + _esc(reg) + "</a>")
    for trial in _as_list(report.get("trials")):
        chips.append('<a class="chip" href="https://clinicaltrials.gov/study/' + quote(trial, safe="") + '" target="_blank" rel="noopener noreferrer">' + _esc(trial) + "</a>")
    return '<div class="chips mr-library__tags" aria-label="企业、产品、技术与监管标签">' + "".join(chips) + "</div>" if chips else ""


def report_body(root: str | Path | None = None, report_id: str = "") -> str | None:
    base = _root(root)
    manifest = load_manifest(base)
    wanted = str(report_id or "").strip()
    report = next((item for item in _visible(manifest) if str(item.get("id") or "") == wanted), None)
    if report is None:
        return None
    rid = str(report.get("id"))
    track_label = TRACK_LABELS.get(str(report.get("track") or ""), str(report.get("track") or ""))
    fragment = ""
    if report.get("html"):
        html_path = _safe_rel(base, str(report.get("html")))
        if html_path is not None:
            fragment = html_path.read_text(encoding="utf-8")
    if not fragment:
        fragment = '<p class="mr-library__meta">正文尚未编译。</p>'

    pdf = _pdf_details(base, report)
    if pdf:
        pdf_url, filename = pdf
        pdf_actions = (
            '<a class="mr-library__button" href="' + _esc(pdf_url) + '" download="' + _esc(filename) + '">下载 PDF</a>'
            '<a class="mr-library__button mr-library__button--secondary" href="' + _esc(pdf_url) + '">阅读 PDF</a>'
        )
        mobile_pdf = '<a href="' + _esc(pdf_url) + '" download="' + _esc(filename) + '">下载 PDF</a>'
    else:
        pdf_actions = '<span class="mr-library__meta">PDF 待生成</span>'
        mobile_pdf = '<a href="#mr-report-actions">PDF 待生成</a>'

    toc = _toc_list(report)
    limitations = _as_list(report.get("limitations"))
    limitation_html = (
        '<section class="mr-library__back-section library-limitations" id="limitations"><h2>研究局限与证据边界</h2>'
        + ('<ul>' + "".join("<li>" + _esc(item) + "</li>" for item in limitations) + "</ul>" if limitations
           else '<p class="mr-library__meta">本报告未单列局限条目；请结合各节证据边界阅读。</p>')
        + "</section>"
    )
    evidence_html = (
        '<section class="mr-library__back-section library-evidence" id="evidence"><h2>来源与证据</h2>'
        '<p class="mr-library__source-intro">原始事实回到公开文件或机构页面；研究团队分析、推断与证据缺口按正文限定语阅读。来源链接在新窗口打开，保留本页阅读位置。</p>'
        + _source_table(report.get("sources") or []) + _quality_panel(report) + "</section>"
    )
    related: list[str] = []
    for rel in _as_list(report.get("related")):
        other = next((item for item in _visible(manifest) if str(item.get("id") or "") == rel), None)
        if other is not None:
            related.append(
                '<li><span class="mr-library__id">' + _esc(other.get("id")) + '</span><br><a href="/library/'
                + quote(str(other.get("id")), safe="") + '">' + _esc(other.get("title") or other.get("id")) + "</a></li>"
            )
    related_html = (
        '<section class="mr-library__back-section library-related"><h2>延伸研究</h2><ul class="mr-library__related-list">'
        + "".join(related) + "</ul></section>"
    ) if related else ""

    page = _page_open("report", "mr-report-top")
    page += '<div class="mr-library__progress" hidden aria-hidden="true"><span class="mr-library__progress-bar"></span></div>'
    page += _utility(rid + " · " + track_label)
    page += (
        '<main id="mr-library-content"><article class="library-report">'
        '<header class="mr-library__shell mr-library__report-hero report-head"><div class="mr-library__report-grid">'
        '<div class="mr-library__report-narrative"><p class="mr-library__eyebrow">' + _esc(rid) + " · " + _esc(track_label) + '</p>'
        '<h1 class="mr-library__report-title">' + _esc(report.get("title") or rid) + "</h1>"
        + ('<p class="mr-library__report-summary lede">' + _esc(report.get("summary")) + "</p>" if report.get("summary") else "")
        + _report_tags(report)
        + '<div class="report-actions mr-library__report-actions" id="mr-report-actions">' + pdf_actions
        + '<button class="mr-library__text-button" type="button" data-copy-link hidden>复制报告链接</button></div>'
        '<p class="mr-library__copy-feedback" data-copy-feedback role="status" aria-live="polite"></p></div>'
        + _publication_meta(report) + "</div></header>"
        '<div class="mr-library__shell mr-library__reading-layout library-layout">'
        '<aside class="mr-library__side library-side"><nav class="mr-library__desktop-toc library-toc" aria-label="报告目录">'
        '<h2 class="mr-library__toc-title">阅读目录</h2>' + toc + '<p class="mr-library__toc-aux"><a href="/library">← 返回研究中心</a></p></nav></aside>'
        '<div class="mr-library__content library-content">'
        '<details class="mr-library__mobile-toc"><summary>阅读目录 · ' + str(len(report.get("toc") or [])) + ' 节</summary>' + toc + "</details>"
        + _takeaways(fragment)
        + '<div class="mr-library__prose library-prose">' + _prepare_fragment(fragment) + "</div>"
        + limitation_html + evidence_html + related_html
        + '<p class="mr-library__footer"><a href="/library">← 返回研究中心</a><a href="#mr-report-top">返回顶部 ↑</a></p>'
        + "</div></div></article></main>"
        '<nav class="mr-library__mobile-actions" aria-label="移动阅读操作"><a href="/library">返回研究中心</a>' + mobile_pdf + "</nav>"
        '<button class="mr-library__button mr-library__return-reading" type="button" data-return-reading hidden>返回上次阅读位置</button>'
        '<dialog class="mr-library__dialog" aria-label="放大研究图表"><div class="mr-library__dialog-bar">'
        '<span class="mr-library__id">FIGURE VIEW</span><button class="mr-library__dialog-close" type="button" data-dialog-zoom aria-label="切换图表原始尺寸">原始尺寸</button><button class="mr-library__dialog-close" type="button" aria-label="关闭图表">关闭</button></div>'
        '<img alt=""><p class="mr-library__dialog-caption"></p></dialog>'
        '<script>' + LIBRARY_JS + "</script></div>"
    )
    return page
