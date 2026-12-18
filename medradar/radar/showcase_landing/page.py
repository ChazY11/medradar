"""Framework-neutral HTML renderer and confined static-asset lookup."""
from __future__ import annotations

import hashlib
import html
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .data import LandingLinks, STATIC_ROOT, case_payload, library_snapshot

ASSET_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}


def esc(value: Any) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def safe_href(value: str) -> str:
    href = str(value or "").strip()
    if not href or not href.startswith(("/", "#", "https://", "http://")) or href.startswith("//"):
        raise ValueError(f"Unsafe or empty landing link: {href!r}")
    return esc(href)


def asset_path(relpath: str = "") -> Path | None:
    """Resolve a static file without allowing traversal or non-asset responses."""

    text = str(relpath or "").replace("\\", "/").strip()
    if not text or text.startswith("/") or ":" in text:
        return None
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if not parts or any(part == ".." for part in parts):
        return None
    target = (STATIC_ROOT / Path(*parts)).resolve()
    try:
        target.relative_to(STATIC_ROOT.resolve())
    except ValueError:
        return None
    return target if target.is_file() and target.suffix.lower() in ASSET_TYPES else None


def asset_media_type(path: str | Path) -> str:
    return ASSET_TYPES.get(Path(path).suffix.lower(), "application/octet-stream")


def _asset(prefix: str, relpath: str) -> str:
    path = asset_path(relpath)
    if path is None:
        raise FileNotFoundError(relpath)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:10]
    return esc(prefix.rstrip("/") + "/" + quote(relpath, safe="/") + "?v=" + digest)


def _external_source(source: dict[str, str]) -> str:
    publisher = source.get("publisher") or source.get("source_type") or "公开来源"
    return (
        '<li><a href="' + safe_href(source.get("url") or "") + '" rel="noopener noreferrer">'
        + esc(source.get("title") or "公开来源") + '</a><span>' + esc(publisher) + '</span></li>'
    )


def _case_section(case: dict[str, Any], links: LandingLinks) -> str:
    if not case.get("available"):
        return (
            '<section class="sc-section" id="case"><p class="sc-kicker">REAL CASE</p>'
            '<h2>真实案例尚未编译。</h2><p><a href="' + safe_href(links.library) + '">进入研究中心</a></p></section>'
        )
    report = case["report"]
    tabs: list[str] = []
    panels: list[str] = []
    for index, step in enumerate(case["steps"]):
        selected = "true" if index == 0 else "false"
        tab_id = "sc-case-tab-" + step["id"]
        panel_id = "sc-case-panel-" + step["id"]
        tabs.append(
            '<button class="sc-case-tab" type="button" role="tab" id="' + tab_id + '" '
            'aria-controls="' + panel_id + '" aria-selected="' + selected + '">'
            '<span>' + esc(step["index"]) + '</span>' + esc(step["label"]) + '</button>'
        )
        panels.append(
            '<section class="sc-case-panel" role="tabpanel" id="' + panel_id + '" aria-labelledby="' + tab_id + '" tabindex="0">'
            '<p class="sc-kicker">' + esc(step["eyebrow"]) + '</p>'
            '<h3>' + esc(step["title"]) + '</h3>'
            '<p class="sc-case-copy">' + esc(step["body"]) + '</p>'
            '<p class="sc-case-note">' + esc(step["note"]) + '</p>'
            '<ul class="sc-source-list">' + ''.join(_external_source(source) for source in step["sources"]) + '</ul>'
            '</section>'
        )
    return (
        '<section class="sc-section sc-case" id="case">'
        '<div class="sc-section-intro"><p class="sc-kicker">EVIDENCE, IN SEQUENCE</p>'
        '<h2>一条证据链，<br>怎样约束一个技术判断。</h2>'
        '<p>以 FARAPULSE 为例。不是把来源堆在页尾，而是让研究对象、监管身份、临床证据与结论边界按顺序接受检查。</p></div>'
        '<div class="sc-case-file">'
        '<div class="sc-case-file-head"><div><span class="sc-file-id">B01</span><h3>' + esc(report["title"]) + '</h3></div>'
        '<div class="sc-case-file-meta"><span>' + esc(case["source_count"]) + ' 条公开来源</span><span>证据截止 ' + esc(report["evidence_cutoff"]) + '</span>'
        '<span>' + esc(report["qc_label"]) + '</span></div></div>'
        '<div data-tabs data-tabs-kind="case"><div class="sc-case-tabs" role="tablist" aria-label="FARAPULSE 证据追溯步骤">'
        + ''.join(tabs) + '</div><div class="sc-case-panels">' + ''.join(panels) + '</div></div>'
        '<div class="sc-case-file-foot"><a class="sc-text-link" href="' + safe_href(links.case) + '">阅读完整 FARAPULSE 研究 <span aria-hidden="true">→</span></a>'
        '<a class="sc-api-link" href="' + safe_href(links.case_api) + '">案例 JSON</a></div>'
        '</div></section>'
    )


def _reports(snapshot: dict[str, Any], links: LandingLinks) -> str:
    rows: list[str] = []
    for report in snapshot["featured"]:
        qc = report.get("qc") or {}
        structural = str(qc.get("structural") or "pending").upper()
        qc_label = "已独立证据核验" if qc.get("evidence_verified") else "结构 QA · " + structural + "，证据待核验"
        href = safe_href(links.library.rstrip("/") + "/" + quote(report["id"], safe=""))
        reading = f' · 约 {report["reading_minutes"]} 分钟' if report.get("reading_minutes") else ""
        rows.append(
            '<article class="sc-report"><a href="' + href + '" class="sc-report-main">'
            '<span class="sc-report-id">' + esc(report["id"]) + '</span>'
            '<span class="sc-report-title"><span class="sc-report-track">' + esc(report["track_label"]) + '</span>'
            '<h3>' + esc(report["title"]) + '</h3><p>' + esc(report["summary"]) + '</p></span>'
            '<span class="sc-report-arrow" aria-hidden="true">↗</span></a>'
            '<div class="sc-report-meta"><span>' + esc(report["source_count"]) + ' 条来源</span>'
            '<span>证据截止 ' + esc(report["evidence_cutoff"]) + esc(reading) + '</span><span>' + esc(qc_label) + '</span></div>'
            '</article>'
        )
    return ''.join(rows)


def render_page(*, links: LandingLinks | None = None, asset_prefix: str = "/showcase/assets") -> str:
    """Render a complete document without importing the existing public page modules."""

    links = links or LandingLinks()
    snapshot = library_snapshot()
    case = case_payload()
    report_count = snapshot["report_count"]
    track_count = snapshot["track_count"]
    generated_date = snapshot["generated_at"][:10] or "当前版本"
    case_report = case.get("report") or {}
    case_sources = case.get("source_count") or 0
    fields = (
        ("01", "医学影像", "CT · MR · 超声 · 影像 AI"),
        ("02", "生命监护", "模块化监护 · 生理传感 · 报警"),
        ("03", "麻醉与呼吸", "气体输送 · 通气 · 闭环控制"),
        ("04", "心血管介入", "PFA · 支架 · 结构性心脏病"),
        ("05", "外科器械", "能量外科 · 吻合 · 数字化工作流"),
        ("06", "医疗机器人", "软组织 · 骨科 · 导管机器人"),
        ("07", "体外诊断", "免疫 · 分子 · 实验室自动化"),
        ("08", "医疗 AI", "监管授权 · 临床使用 · 生命周期"),
        ("09", "前沿平台", "神经调控 · 生物传感 · 技术迁移"),
    )
    field_html = ''.join(
        '<li><span>' + esc(index) + '</span><strong>' + esc(name) + '</strong><small>' + esc(detail) + '</small></li>'
        for index, name, detail in fields
    )
    capabilities = (
        ("主动变化监测", "产品、企业、临床与安全变化分开呈现；来源日期与 MedRadar 首次发现时间不混用。", links.workbench, "打开今日情报"),
        ("器械身份与档案", "从 K / P 号、品牌、型号或企业进入器械档案，区分基础批准、补充批准与产品代际。", links.research_device, "查看 P230035"),
        ("官方证据分层", "FDA 文件原句、标题级直接研究与公司级线索分别标记，不把弱关联写成产品事实。", links.research_device, "查看证据档案"),
        ("技术领域阅读", "按 FDA 产品码与专科进入技术领域，规模读数与覆盖边界同时出现。", links.areas, "浏览技术领域"),
        ("深度研究出版", "围绕具体产品平台组织技术架构、代际、临床证据、失效模式与研发启示。", links.library, "进入研究中心"),
        ("数据缺口披露", "专利、论文、试验与企业覆盖按实际采集状态说明；未抓取不被写成没有记录。", links.sources, "检查数据覆盖"),
    )
    capability_html = ''.join(
        '<article class="sc-capability"><h3>' + esc(title) + '</h3><p>' + esc(body) + '</p>'
        '<a class="sc-text-link" href="' + safe_href(href) + '">' + esc(label) + ' <span aria-hidden="true">→</span></a></article>'
        for title, body, href, label in capabilities
    )
    hero_case = ""
    if case.get("available"):
        hero_case = (
            '<aside class="sc-docket" aria-label="真实研究卷宗摘要">'
            '<div class="sc-docket-head"><span>EVIDENCE DOCKET</span><span>B01 / V' + esc(case_report.get("version") or "") + '</span></div>'
            '<p class="sc-docket-object">BOSTON SCIENTIFIC / FARAPULSE</p>'
            '<h2>下一代技术平台，<br>怎样越过产业化门槛？</h2>'
            '<p class="sc-docket-question">研究对象不是“再做一根五瓣导管”。导管形态、脉冲剂量、心电接口、标测平台与制造验证必须一起进入答案。</p>'
            '<div class="sc-docket-evidence"><span>P230030</span><span>ADVENT</span><span>' + esc(case_sources) + ' SOURCES</span></div>'
            '<div class="sc-docket-foot"><span>' + esc(case_report.get("qc_label") or "") + '</span>'
            '<a href="' + safe_href(links.case) + '" aria-label="打开 FARAPULSE 完整研究">打开卷宗 <span aria-hidden="true">↗</span></a></div>'
            '</aside>'
        )

    document = f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#f8f5ee">
<meta name="description" content="MedRadar 面向医疗器械研发、产品与战略团队，将监管记录、临床研究、论文、专利与企业披露组织成可追溯的技术情报。">
<meta property="og:title" content="MedRadar · 医疗器械技术情报"><meta property="og:description" content="Medical Device Intelligence, Built on Evidence."><meta property="og:type" content="website">
<title>MedRadar · 医疗器械技术情报，每个判断都回到证据</title>
<link rel="icon" href="{_asset(asset_prefix, 'assets/mark.svg')}" type="image/svg+xml">
<link rel="stylesheet" href="{_asset(asset_prefix, 'showcase.css')}">
<script src="{_asset(asset_prefix, 'showcase.js')}" defer></script></head>
<body class="sc-page"><a class="sc-skip" href="#content">跳到正文</a>
<header class="sc-header" id="top"><div class="sc-shell sc-header-inner">
<a class="sc-brand" href="#top" aria-label="MedRadar 首页"><img src="{_asset(asset_prefix, 'assets/mark.svg')}" width="34" height="34" alt=""><span><strong>MedRadar</strong><small>MEDICAL DEVICE INTELLIGENCE</small></span></a>
<nav class="sc-desktop-nav" aria-label="主导航"><a href="#product">产品</a><a href="#case">真实案例</a><a href="#research">深度研究</a><a href="#method">研究方法</a><a href="{safe_href(links.github)}" rel="noopener noreferrer">GitHub ↗</a></nav>
<a class="sc-button sc-button-small sc-header-cta" href="{safe_href(links.workbench)}">进入工作台 <span aria-hidden="true">→</span></a>
<details class="sc-mobile-nav" data-mobile-nav><summary>菜单</summary><nav aria-label="移动端导航"><a href="#product">产品</a><a href="#case">真实案例</a><a href="#research">深度研究</a><a href="#method">研究方法</a><a href="{safe_href(links.github)}" rel="noopener noreferrer">GitHub ↗</a><a href="{safe_href(links.workbench)}">进入情报工作台 →</a></nav></details>
</div></header>
<main id="content" data-report-count="{report_count}">
<section class="sc-hero"><div class="sc-shell sc-hero-grid"><div class="sc-hero-copy">
<p class="sc-kicker">MEDICAL DEVICE INTELLIGENCE</p>
<h1>医疗器械技术情报，<br>每个判断都回到证据</h1>
<p class="sc-hero-en">Medical Device Intelligence,<br>Built on Evidence.</p>
<p class="sc-hero-lede">主动发现公开变化，把 FDA 监管记录、器械档案、临床研究、论文、专利与企业披露放回同一条证据链。为研发、产品与战略团队提供可以核验的技术判断。</p>
<div class="sc-actions"><a class="sc-button" data-showcase-action="workbench" href="{safe_href(links.workbench)}">进入情报工作台 <span aria-hidden="true">→</span></a><a class="sc-button sc-button-secondary" data-showcase-action="library" href="{safe_href(links.library)}">浏览深度研究</a></div>
<a class="sc-case-link" href="#case">查看 FARAPULSE 真实案例 <span aria-hidden="true">↓</span></a>
</div>{hero_case}</div>
<div class="sc-shell sc-snapshot" aria-label="当前研究库快照"><div><strong>{report_count}</strong><span>份已发布深度研究</span></div><div><strong>{track_count}</strong><span>个研究方向</span></div><div><strong>{case_sources}</strong><span>条 FARAPULSE 案例来源</span></div><p>当前编译清单 · {esc(generated_date)}<br>发布不等于全部证据已独立核验</p></div>
</section>
<section class="sc-audience"><div class="sc-shell"><span>为医疗器械研发工程师</span><span>研发总监</span><span>产品经理</span><span>竞争情报团队</span><span>企业战略负责人</span><span>医疗科技研究者</span></div></section>
<section class="sc-section" id="product"><div class="sc-shell">
<div class="sc-section-intro sc-split-intro"><div><p class="sc-kicker">THE ACTUAL PRODUCT</p><h2>真实产品，<br>真实证据状态。</h2></div><p>这里没有重绘一张理想化仪表盘。下面两张图来自当前生产页面，保留真实的研究密度、证据标签与缺口提示。</p></div>
<div class="sc-product-viewer" data-tabs data-tabs-kind="screenshots"><div class="sc-viewer-bar"><div class="sc-viewer-tabs" role="tablist" aria-label="真实产品界面"><button type="button" role="tab" id="sc-shot-tab-research" aria-controls="sc-shot-research" aria-selected="true">深度研究 · B01</button><button type="button" role="tab" id="sc-shot-tab-device" aria-controls="sc-shot-device" aria-selected="false">器械档案 · P230035</button></div><span>PRODUCTION CAPTURE · 2026-12-19</span></div>
<figure class="sc-shot" role="tabpanel" id="sc-shot-research" aria-labelledby="sc-shot-tab-research" tabindex="0"><img src="{_asset(asset_prefix, 'assets/production-research.svg')}" width="1080" height="788" loading="lazy" alt="MedRadar 生产站 FARAPULSE B01 深度研究报告真实界面，显示报告摘要、证据截止、目录与正文"><figcaption><span>真实研究阅读界面 · 局部截图</span><a href="{safe_href(links.case)}" rel="noopener noreferrer">打开原页面 ↗</a></figcaption></figure>
<figure class="sc-shot" role="tabpanel" id="sc-shot-device" aria-labelledby="sc-shot-tab-device" tabindex="0"><img src="{_asset(asset_prefix, 'assets/production-device.svg')}" width="1080" height="788" loading="lazy" alt="MedRadar 生产站 AGENT P230035 器械档案真实界面，显示监管身份、证据缺口和官方证据分层"><figcaption><span>真实器械证据档案 · 局部截图</span><a href="{safe_href(links.research_device)}" rel="noopener noreferrer">打开原页面 ↗</a></figcaption></figure>
</div><p class="sc-capture-note">截图只作界面证明；最新数据与完整内容以原页面为准。</p>
</div></section>
<section class="sc-section sc-problem"><div class="sc-shell"><div class="sc-section-intro"><p class="sc-kicker">WHY MEDRADAR</p><h2>研发情报的难点，<br>不是再找一个搜索框。</h2></div>
<div class="sc-problem-rows"><article><h3>披露散落在不同系统</h3><p>监管决定、试验登记、论文、专利与企业公告各自回答一部分问题。MedRadar 以企业、产品、监管编号和技术领域重新组织这些公开记录。</p></article><article><h3>动态不等于技术判断</h3><p>一条新闻告诉你发生了什么，却很少回答产品身份、代际变化和证据强度。MedRadar 让事件继续通向 FDA 原文、临床研究与失效记录。</p></article><article><h3>空白经常被误读成“没有”</h3><p>没有取到、匹配不到与公开资料里没有，是三种不同状态。页面保留原因码和覆盖范围，避免从沉默中生成结论。</p></article></div>
</div></section>
<section class="sc-section" id="capabilities"><div class="sc-shell"><div class="sc-section-intro sc-split-intro"><div><p class="sc-kicker">FROM SIGNAL TO DOSSIER</p><h2>从发现变化，<br>到完成研究。</h2></div><p>每条路径都落在现有产品页面上。能力不靠夸张数字包装，而靠访客可以立即打开的工作流证明。</p></div><div class="sc-capability-list">{capability_html}</div></div></section>
<div class="sc-shell">{_case_section(case, links)}</div>
<section class="sc-section sc-research" id="research"><div class="sc-shell"><div class="sc-section-intro sc-split-intro"><div><p class="sc-kicker">MEDRADAR RESEARCH</p><h2>不是行业快评，<br>是可以核查的研究档案。</h2></div><div><p>每份报告携带证据截止、公开来源、研究局限与 QA 状态。以下是当前研究库中的精选报告。</p><a class="sc-text-link" href="{safe_href(links.library)}">查看全部 {report_count} 份研究 <span aria-hidden="true">→</span></a></div></div>
<div class="sc-report-list">{_reports(snapshot, links)}</div></div></section>
<section class="sc-section" id="fields"><div class="sc-shell sc-fields-grid"><div class="sc-section-intro"><p class="sc-kicker">TECHNOLOGY SCOPE</p><h2>围绕技术本身，<br>建立研究索引。</h2><p>从成熟产品的代际变化，到下一代平台的证据缺口。研究范围按实际报告与可用数据持续扩展，不把方向清单写成覆盖率承诺。</p><a class="sc-text-link" href="{safe_href(links.areas)}">查看 FDA 技术领域分布 <span aria-hidden="true">→</span></a></div><ol class="sc-field-list">{field_html}</ol></div></section>
<section class="sc-section sc-method" id="method"><div class="sc-shell"><div class="sc-section-intro"><p class="sc-kicker">RESEARCH DISCIPLINE</p><h2>证据纪律，<br>写在页面里。</h2></div><ol class="sc-method-steps"><li><span>01 / DISCOVER</span><h3>发现</h3><p>区分来源发布日期与系统首次发现时间。旧文件今天被抓到，不会被写成今天发生。</p></li><li><span>02 / VERIFY</span><h3>核验</h3><p>结论回到监管机构、原始论文、试验登记、专利或法定披露。无法读取的表格不补数。</p></li><li><span>03 / RELATE</span><h3>关联</h3><p>产品级、公司级与文本提及分层；基础批准与后续补充分开，召回与不良事件不混为一类。</p></li><li><span>04 / PUBLISH</span><h3>出版</h3><p>报告附证据截止、研究局限与 QA 状态。证据待核验就明确写出，不以发布状态替代核验。</p></li></ol>
<div class="sc-boundary"><strong>MedRadar 不是实时资讯流。</strong><p>不用记录数推算市场份额，不把历史回放包装成预测，也不把尚未取到的数据写成不存在。哪些源可用、哪些覆盖不足，公开摆在数据覆盖页。</p><a href="{safe_href(links.sources)}">查看数据来源、规模口径与已知缺口 <span aria-hidden="true">→</span></a></div>
</div></section>
<section class="sc-section sc-open" id="open"><div class="sc-shell sc-open-grid"><div><p class="sc-kicker">OPEN RESEARCH</p><h2>研究方法与代码，<br>公开接受检查。</h2></div><div><p>MedRadar 主仓库以 MIT 许可证开放。产品边界、研究协议、实验记录与已知问题都可以直接阅读，不要求访客先相信一句宣传语。</p><div class="sc-open-links"><a class="sc-button" href="{safe_href(links.github)}" rel="noopener noreferrer">打开 GitHub 仓库 <span aria-hidden="true">↗</span></a><a class="sc-text-link" href="{safe_href(links.vision)}" rel="noopener noreferrer">阅读产品边界</a><a class="sc-text-link" href="{safe_href(links.research_source)}" rel="noopener noreferrer">浏览研究目录</a></div></div></div></section>
</main>
<footer class="sc-footer"><div class="sc-shell"><div class="sc-footer-top"><a class="sc-brand sc-brand-footer" href="#top"><img src="{_asset(asset_prefix, 'assets/mark.svg')}" width="40" height="40" alt=""><span><strong>MedRadar</strong><small>BUILT ON EVIDENCE</small></span></a><p>洞察全球医疗器械技术演进。<br>让每个技术判断，都能回到公开证据。</p></div>
<div class="sc-footer-grid"><div><h2>产品</h2><a href="{safe_href(links.workbench)}">情报工作台</a><a href="{safe_href(links.research_device)}">器械证据档案</a><a href="{safe_href(links.areas)}">技术领域</a></div><div><h2>研究</h2><a href="{safe_href(links.library)}">研究中心</a><a href="{safe_href(links.case)}">FARAPULSE 案例</a><a href="{safe_href(links.sources)}">数据覆盖与缺口</a></div><div><h2>开放</h2><a href="{safe_href(links.github)}" rel="noopener noreferrer">GitHub</a><a href="{safe_href(links.vision)}" rel="noopener noreferrer">产品与研究边界</a><a href="{safe_href(links.case_api)}">案例数据接口</a></div></div>
<div class="sc-footer-legal"><p>页面中出现的医疗器械企业与产品均为公开研究对象，不构成合作、背书或商业关系声明。研究内容不构成临床、投资、专利自由实施或法律意见。</p><span>© 2026 MedRadar · MIT License</span></div>
</div></footer></body></html>'''
    return document
