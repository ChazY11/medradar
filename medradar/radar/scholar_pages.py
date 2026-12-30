"""Server-rendered MedRadar Scholar pages: /scholar and /scholar/similar."""
from __future__ import annotations

import html
from fastapi import APIRouter, Query
from fastapi.responses import HTMLResponse

from .scholar import index_stats, search, similar
from .pages import layout

router = APIRouter()


def _e(value) -> str:
    return html.escape(str(value or ""), quote=True)


_SCH_SCOPE_ZH = {"local": "本地索引", "external": "公开外部来源", "both": "本地 + 外部"}
_SCH_SORT_ZH = {"relevance": "相关性", "date": "时间最新", "citations": "引用次数"}
_SCH_STATUS_ZH = {"ok": "正常", "partial": "部分可用", "partial_error": "部分可用", "error": "不可用",
                  "failed": "不可用", "unavailable": "不可用", "timeout": "超时", "skipped": "未查询"}
_SCH_SOURCE_ZH = {"local": "本地索引", "pubmed": "PubMed", "europepmc": "Europe PMC", "openalex": "OpenAlex",
                  "crossref": "Crossref", "pubmed_elink": "PubMed ELink", "semantic_scholar": "Semantic Scholar"}


def _sch_scope_label(value) -> str:
    s = str(value or "").strip()
    return _SCH_SCOPE_ZH.get(s, "本地索引" if not s else s)


def _sch_sort_label(value) -> str:
    s = str(value or "").strip()
    return _SCH_SORT_ZH.get(s, "相关性" if not s else s)


def _sch_status_label(value) -> str:
    s = str(value or "").strip().lower()
    if s in _SCH_STATUS_ZH:
        return _SCH_STATUS_ZH[s]
    return "状态未标注" if s and all(c.isascii() for c in s) else (s or "—")


def _sch_source_label(value) -> str:
    s = str(value or "").strip()
    return _SCH_SOURCE_ZH.get(s.lower(), "公开来源" if s and all(c.isascii() for c in s) else (s or "—"))


def _sch_reason_zh(value) -> str:
    s = str(value or "")
    for a, b in (("abstract matched:", "摘要匹配："), ("fulltext matched:", "全文匹配："), ("title matched:", "标题匹配："),
                 ("linked product/company metadata present", "已关联产品 / 公司信息"),
                 ("pubmed_elink:pubmed_pubmed:neighbor_score", "PubMed 主题 / 引用相似推荐"),
                 ("pubmed_elink:", "PubMed ELink："), ("neighbor_score", "主题 / 引用相似度"),
                 ("local_record", "本地索引记录")):
        s = s.replace(a, b)
    s = s.replace("摘要匹配： ", "摘要匹配：").replace("全文匹配： ", "全文匹配：").replace("标题匹配： ", "标题匹配：")
    if s.strip() in ("local", "external"):
        return _sch_source_label(s.strip())
    return s


def _sch_paper_original_target(r: dict):
    pmcid = str(r.get("pmcid") or "").strip().upper()
    if pmcid:
        return ("查看论文原文（PMC） ↗", "https://pmc.ncbi.nlm.nih.gov/articles/" + pmcid + "/")
    pmid = str(r.get("pmid") or "").strip()
    if pmid.isdigit():
        return ("查看 PubMed 原文 ↗", "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/")
    doi = str(r.get("doi") or "").strip()
    if doi:
        from urllib.parse import quote as _quote
        return ("查看 DOI 原文 ↗", "https://doi.org/" + _quote(doi, safe="/()"))
    url = str(r.get("url") or "").strip()
    if url.startswith(("http://", "https://")):
        return ("查看论文原文 ↗", url)
    return None


def _sch_primary_link(r: dict) -> str:
    target = _sch_paper_original_target(r)
    if not target:
        return ""
    label, url = target
    return ('<p class="small" style="margin:6px 0">'
            f'<a class="paper-primary-link" href="{_e(url)}" target="_blank" rel="noopener noreferrer"'
            f' aria-label="打开论文原始资料" style="display:inline-flex;align-items:center;min-height:44px;'
            'padding:6px 10px;border:1px solid #1a5fb4;border-radius:6px;font-weight:700;text-decoration:none">'
            f'{_e(label)}</a></p>')


def _status_badges(status: dict) -> str:
    bits = []
    for name, value in (status or {}).items():
        bits.append(f'<span class="small" style="display:inline-block;margin:2px 6px 2px 0;padding:2px 7px;border:1px solid #cbd5e1;border-radius:999px">{_e(_sch_source_label(name))}: {_e(_sch_status_label(value))}</span>')
    return " ".join(bits)

@router.get("/scholar", response_class=HTMLResponse)
def scholar_page(q: str = Query("", max_length=500), scope: str = Query("local", pattern="^(local|external|both)$"),
                 sort: str = Query("relevance", pattern="^(relevance|date|citations)$")):
    stats = index_stats()
    form = f'''<div class="card" style="margin:18px 0">
<form method="get" action="/scholar" class="search" style="flex-wrap:wrap;gap:8px">
<input type="search" name="q" value="{_e(q)}" placeholder="中文/英文/缩写/产品名/公司/DOI/PMID/PMCID" aria-label="学术检索">
<select name="scope" aria-label="检索范围"><option value="local" {"selected" if scope=="local" else ""}>本地索引</option><option value="external" {"selected" if scope=="external" else ""}>公开外部来源</option><option value="both" {"selected" if scope=="both" else ""}>本地 + 外部</option></select>
<select name="sort" aria-label="排序"><option value="relevance" {"selected" if sort=="relevance" else ""}>相关性</option><option value="date" {"selected" if sort=="date" else ""}>时间最新</option><option value="citations" {"selected" if sort=="citations" else ""}>引用次数</option></select>
<button type="submit">检索论文</button>
</form>
<p class="small muted">默认只用本地索引；选择公开外部来源才会向 PubMed / Europe PMC / OpenAlex / Crossref 发送查询。企业未公开研发问题、机密项目词请使用本地索引。</p>
<p class="small muted">本地实体 {int(stats.get("total_papers") or 0):,} · 标题 {int(stats.get("with_title") or 0):,} · 摘要 {int(stats.get("with_abstract") or 0):,} · 全文 {int(stats.get("with_fulltext") or 0):,} · PMID {int(stats.get("with_pmid") or 0):,} · DOI {int(stats.get("with_doi") or 0):,}</p>
</div>'''
    if not q.strip():
        body = '<p class="lede">MedRadar Scholar：从中文、英文、缩写、产品名、公司名、自然语言研发问题或 DOI/PMID/PMCID 找到研究论文，并继续查看相似论文与关联证据。</p>' + form + '<p class="small muted">示例：<a href="/scholar?q=%E8%84%89%E5%86%B2%E7%94%B5%E5%9C%BA%E6%B6%88%E8%9E%8D">脉冲电场消融</a> · <a href="/scholar?q=PFA">PFA</a> · <a href="/scholar?q=FARAWAVE+31mm">FARAWAVE 31mm</a> · <a href="/scholar?q=%E8%A1%80%E6%B0%A7%E8%BF%90%E5%8A%A8%E4%BC%AA%E5%BD%B1">血氧运动伪影</a> · <a href="/scholar?q=%E5%91%BC%E5%90%B8%E6%9C%BA%E4%BA%BA%E6%9C%BA%E4%B8%8D%E5%90%8C%E6%AD%A5">呼吸机人机不同步</a> · <a href="/scholar/similar?id=40412875">PMID 40412875 相似论文</a></p>'
        return HTMLResponse(layout(title="MedRadar Scholar · 学术情报检索", body=body, active="scholar"))
    try:
        result = search(q, limit=20, scope=scope, sort=sort)
    except Exception as exc:  # noqa: BLE001
        body = form + f'<div class="gap"><b>本次检索暂时不可用：</b>{_e(type(exc).__name__)}: {_e(exc)}</div>'
        return HTMLResponse(layout(title="Scholar 检索错误 · MedRadar", body=body, active="device"))
    exp = result.get("expanded") or {}
    terms = "、".join(exp.get("expanded_terms") or []) or "—"
    notes = "；".join(exp.get("notes") or [])
    status = result.get("status") or {}
    overall = result.get("overall_status") or ("ok" if all(v == "ok" for v in status.values()) else "partial")
    head = f'<h1>Scholar 检索：{_e(q)}</h1>{form}'
    head += f'<div class="card"><p class="small"><b>实际查询扩展：</b>{_e(terms)}</p>'
    if notes: head += f'<p class="small muted">{_e(notes)}</p>'
    head += f'<p class="small muted">范围：{_e(_sch_scope_label(scope))} · 排序：{_e(_sch_sort_label(sort))} · 命中 {int(result.get("total") or 0):,} 篇 · 本地 {int(result.get("local_total", result.get("total") or 0) or 0):,} 篇 · 耗时约 {result.get("timing_ms", "—")} ms · 状态：{_e(_sch_status_label(overall))}</p>'
    head += f'<p class="small muted">{_status_badges(status)}</p>'
    if result.get("note"): head += f'<p class="small muted">{_e(result.get("note"))}</p>'
    if result.get("external_fallback"): head += '<p class="small muted">本地未收录该标识符；已使用公开 PubMed/Europe PMC 解析，结果已标注外部来源。</p>'
    head += '</div>'
    cards = []
    for r in result.get("results") or []:
        pid = r.get("paper_id") or r.get("pmid") or r.get("doi") or ""
        link = f'/paper?id={_e(pid)}' if pid else (r.get("url") or "#")
        ids = []
        if r.get("pmid"): ids.append("PMID " + str(r["pmid"]))
        if r.get("pmcid"): ids.append(str(r["pmcid"]))
        if r.get("doi"): ids.append("DOI " + str(r["doi"]))
        reasons = _sch_reason_zh("；".join(str(x) for x in (r.get("match_reasons") or [])[:4]))
        ext_link = (' · <a href="' + _e(r.get("url")) + '">外部记录</a>') if r.get("url") else ""
        orig_html = _sch_primary_link(r)
        cards.append(f'''<div class="card" style="margin:12px 0">
<div><a href="{_e(link)}"><b>{_e(r.get("title") or "(无标题)")}</b></a></div>
<p class="small muted">{_e(r.get("journal"))} · {_e(str(r.get("published_at") or "")[:10])} · 来源：{_e(_sch_source_label(r.get("origin")))} {_e(" ".join(ids))}</p>
{orig_html}
<p class="small">摘要可用: {"是" if r.get("abstract_available") else "否"} · 全文可用: {"是" if r.get("fulltext_available") else "否"}{(" · 开放获取: 是" if r.get("open_access") else "")}</p>
<p class="small">{_e((r.get("snippet") or r.get("abstract") or "")[:360])}</p>
<p class="small muted">匹配原因：{_e(reasons or "—")}</p>
<p class="small"><a href="/scholar/similar?id={_e(pid or r.get("pmid") or r.get("doi") or "")}">查看相似论文 →</a>{ext_link}</p>
</div>''')
    body = head + (f'<p class="small muted">显示前 {len(cards)} 条（共 {int(result.get("total") or 0):,} 条）</p>' if cards else '<div class="gap">当前范围内没有可显示的结果。请查看上方各来源状态；外部来源失败时会显示为不可用，而不是“0 篇论文”。</div>') + "".join(cards)
    return HTMLResponse(layout(title=f"Scholar · {q[:40]} · MedRadar", body=body, active="device"))


@router.get("/scholar/similar", response_class=HTMLResponse)
def scholar_similar_page(id: str = Query(..., min_length=1, max_length=200), limit: int = Query(20, ge=1, le=50),
                         include_external: bool = Query(True)):
    try:
        result = similar(id, limit=limit, include_external=include_external)
    except Exception as exc:  # noqa: BLE001
        return HTMLResponse(layout(title="Scholar 相似论文错误 · MedRadar", body=f'<div class="gap"><b>相似推荐暂时不可用：</b>{_e(type(exc).__name__)}: {_e(exc)}</div>', active="device"))
    paper = result.get("paper")
    _st = result.get("status") or {}
    _overall = result.get("overall_status") or ("ok" if _st and all(_v == "ok" for _v in _st.values()) else "partial")
    _sim_title = _e((paper or {}).get("title") or "相关论文")
    head = f'<h1>相似论文：{_sim_title}</h1><p class="small muted">状态：{_e(_sch_status_label(_overall))} · 耗时约 {result.get("timing_ms", "—")} ms</p>'
    if paper:
        head += f'<div class="card"><p><b>{_e(paper.get("title"))}</b></p><p class="small muted">{_e(paper.get("journal"))} · {_e(str(paper.get("published_at") or "")[:10])} · PMID {_e(paper.get("pmid"))} · DOI {_e(paper.get("doi"))}</p>{_sch_primary_link(paper)}<p class="small"><a href="/paper?id={_e(paper.get("paper_id"))}">打开本地论文页 →</a></p></div>'
    ext = (result.get("external") or {}).get("pubmed_elink") or {}
    body = head + f'<div class="card"><p class="small"><b>PubMed ELink 相似论文：</b>状态：{_e(_sch_status_label(ext.get("status")))} · 去重候选 {int(ext.get("total") or 0):,} 篇 · 下方显示 {len(ext.get("results") or [])} 篇（按主题 / 引用相似度推荐，不等于产品直接证据）</p>'
    if ext.get("error"): body += f'<p class="small muted">错误：{_e(ext.get("error"))}</p>'
    body += '</div>'
    for r in ext.get("results") or []:
        body += f'<div class="card" style="margin:10px 0"><p><a href="https://pubmed.ncbi.nlm.nih.gov/{_e(r.get("pmid"))}/" target="_blank" rel="noopener noreferrer"><b>{_e(r.get("title") or r.get("pmid"))}</b></a></p><p class="small muted">PMID {_e(r.get("pmid"))} · {_e(r.get("journal"))} · {_e(str(r.get("published_at") or "")[:10])} · {_e(_sch_reason_zh(r.get("reason")))}</p><p class="small"><a href="/paper?id={_e(r.get("pmid"))}">本地反查</a></p></div>'
    local = result.get("local") or []
    if local:
        body += f'<h2>本地相似（标题/摘要）</h2>'
        for r in local[:12]:
            body += f'<div class="card" style="margin:10px 0"><p><a href="/paper?id={_e(r.get("paper_id"))}"><b>{_e(r.get("title"))}</b></a></p><p class="small muted">{_e(r.get("journal"))} · {_e(str(r.get("published_at") or "")[:10])} · {_e(_sch_reason_zh(r.get("reason")))}</p>{_sch_primary_link(r)}</div>'
    body += '<p class="small muted"><a href="/scholar">← 返回 Scholar 检索</a></p>'
    return HTMLResponse(layout(title=f"Scholar 相似论文 · {id[:40]} · MedRadar", body=body, active="device"))


@router.get("/scholar/relations", response_class=HTMLResponse)
def scholar_relations_page(id: str = Query(..., min_length=1, max_length=200), limit: int = Query(20, ge=1, le=50)):
    try:
        from .scholar_relations import relations
        r = relations(id, limit=limit, include_external=True)
    except Exception as exc:  # noqa: BLE001
        return HTMLResponse(layout(title="Scholar 关系错误 · MedRadar", body=f'<div class="gap"><b>关系数据暂不可用：</b>{_e(type(exc).__name__)}: {_e(exc)}</div>', active="device"))
    paper = r.get("paper") or {}
    _rel_title = (paper.get("title") or "相关论文") if isinstance(paper, dict) else "相关论文"
    body = f'<h1>论文关系：{_e(_rel_title)}</h1><p class="small muted">总体状态：{_e(_sch_status_label(r.get("overall_status")))}</p>'
    if paper:
        body += f'<div class="card"><p><b>{_e(paper.get("title"))}</b></p><p class="small muted">关联产品：{_e(", ".join(r.get("products") or []) or "—")} · 关联公司：{_e(", ".join(r.get("companies") or []) or "—")}</p>{_sch_primary_link(paper)}</div>'
    for key, title, reason in (("citations", "引用该论文的工作", "引用关系"), ("references", "该论文引用的工作", "参考文献关系")):
        sec = r.get(key) or {}
        body += f'<h2>{title}（{int(sec.get("total") or 0):,}）</h2><p class="small muted">来源：Europe PMC {_e(_sch_status_label(sec.get("status")))}；这是{reason}，不等于同产品证据。</p>'
        if sec.get("error"): body += f'<p class="small muted">错误：{_e(sec.get("error"))}</p>'
        for x in (sec.get("results") or [])[:limit]:
            body += f'<div class="card" style="margin:8px 0"><p><a href="{_e(x.get("url"))}" target="_blank" rel="noopener noreferrer">{_e(x.get("title"))}</a></p><p class="small muted">{_e(x.get("journal"))} · {_e(x.get("published_at"))} · {_e(x.get("authors"))}</p></div>'
    for key, title in (("patents", "相关专利（本地覆盖，不等于完整专利检索）"), ("trials", "相关临床试验（本地覆盖）")):
        sec = r.get(key) or {}
        _scope = sec.get("matched_by", "none")
        _scope_zh = "产品级" if _scope == "product" else ("公司级回退" if _scope == "company" else "无匹配")
        body += f'<h2>{title}（{int(sec.get("total") or 0):,}）</h2><p class="small muted">状态：{_e(_sch_status_label(sec.get("status")))} · 匹配层级：{_e(_scope_zh)}（产品级 {sec.get("product_total", "—")} / 公司级 {sec.get("company_total", "—")}）；{_e(sec.get("note"))}</p>'
        for x in (sec.get("results") or [])[:5]:
            label = x.get("title") or x.get("nct_id"); body += f'<div class="card" style="margin:8px 0"><p><a href="{_e(x.get("url"))}" target="_blank" rel="noopener noreferrer">{_e(label)}</a></p><p class="small muted">{_e(x.get("patent_date") or x.get("start_date") or "")} {_e(x.get("lead_sponsor") or x.get("organization") or "")}</p></div>'
    body += '<p class="small muted"><a href="/scholar">← 返回 Scholar 检索</a> · <a href="/scholar/similar?id=' + _e(id) + '">查看相似论文 →</a></p>'
    _rel_title = str((paper or {}).get("title") or "").strip() if isinstance(paper, dict) else ""
    _rel_page_title = (f"Scholar 论文关系 · {_rel_title[:40]} · MedRadar" if _rel_title else "Scholar 论文关系 · MedRadar")
    return HTMLResponse(layout(title=_rel_page_title, body=body, active="device"))

def _paper_status_label(paper: dict) -> str:
    if paper.get("fulltext_available") or (paper.get("fulltext_status") or "") in ("archived", "json_sections") or int(paper.get("fulltext_chars") or 0) > 0:
        return "已收录全文"
    if paper.get("abstract") and paper.get("abstract_available", True):
        return "仅有摘要"
    if paper.get("title") or paper.get("authors") or paper.get("journal") or paper.get("doi") or paper.get("pmid"):
        return "仅有元数据"
    return "仅有外部标识符"


def _paper_links(paper: dict, identifier: str) -> list[tuple[str, str]]:
    from .scholar_terms import detect_identifier
    ident = detect_identifier(identifier) or {}
    links = []
    pmid = str(paper.get("pmid") or (ident.get("value") if ident.get("type") == "pmid" else "") or "").strip()
    pmcid = str(paper.get("pmcid") or (ident.get("value") if ident.get("type") == "pmcid" else "") or "").strip()
    doi = str(paper.get("doi") or (ident.get("value") if ident.get("type") == "doi" else "") or "").strip()
    if pmid.isdigit():
        links.append(("PubMed 原始入口", "https://pubmed.ncbi.nlm.nih.gov/" + pmid + "/"))
    if pmcid:
        links.append(("PMC 公开全文入口", "https://pmc.ncbi.nlm.nih.gov/articles/" + pmcid + "/"))
    if doi:
        links.append(("DOI 原始出版入口", "https://doi.org/" + doi))
    url = str(paper.get("paper_url") or paper.get("url") or "")
    if url.startswith(("http://", "https://")) and all(url != u for _, u in links):
        links.append(("原始出版/全文页面", url))
    return links


def unified_paper_html(identifier: str) -> str:
    """Unified /paper detail: local Scholar -> local metadata/abstract -> allowed public fallback."""
    from .scholar import resolve_paper_detail, similar
    from .scholar_terms import detect_identifier
    from .pages import layout
    ident = detect_identifier(identifier) or {}
    resolved = resolve_paper_detail(identifier)
    paper = resolved.get("paper")
    origin = resolved.get("origin") or "external"
    source_error = resolved.get("source_error") or ""
    if not paper:
        links = []
        if ident.get("type") == "pmid":
            links.append(("PubMed 原始入口", "https://pubmed.ncbi.nlm.nih.gov/" + ident["value"] + "/"))
        if ident.get("type") == "doi":
            links.append(("DOI 原始出版入口", "https://doi.org/" + ident["value"]))
        if ident.get("type") == "pmcid":
            links.append(("PMC 入口", "https://pmc.ncbi.nlm.nih.gov/articles/" + ident["value"] + "/"))
        status = "尚未找到该论文" if source_error == "not_found" else "外部来源暂时不可用"
        link_html = "".join('<p><a href="' + _e(u) + '" target="_blank" rel="noopener noreferrer">' + _e(label) + ' ↗</a></p>' for label, u in links)
        if source_error == "busy":
            status = "外部查询正忙，请稍后重试"
            detail = "本地索引未收录该标识；外部公开来源当前并发查询已满，尚未完成核对，请稍后重试。"
        else:
            detail = "本地索引与外部公开来源均未返回可展示记录。"
        body = ('<h1>论文详情</h1><div class="card"><p><b>' + _e(status) + '</b></p>'
                + '<p class="small muted">查询标识：' + _e(identifier) + '；' + _e(detail) + ('来源状态：' + _e(source_error) if source_error else '') + '</p>'
                + '<p class="small muted">仅缺少本地全文不代表没有论文；以下原始入口可直接核对。</p>' + link_html
                + '<p><a href="/scholar">← 返回 Scholar</a></p></div>')
        return layout(title="论文详情 · MedRadar", body=body, active="device")
    status = _paper_status_label(paper)
    title = str(paper.get("title") or paper.get("title_zh") or identifier)
    zh = str(paper.get("title_zh") or "")
    authors = paper.get("authors") or ""
    if isinstance(authors, list): authors = "; ".join(str(x) for x in authors)
    aff = paper.get("affiliations") or ""
    if isinstance(aff, list): aff = "; ".join(str(x) for x in aff)
    links = _paper_links(paper, identifier)
    link_html = "".join('<p><a href="' + _e(u) + '" target="_blank" rel="noopener noreferrer">' + _e(label) + ' ↗</a></p>' for label, u in links)
    abstract = str(paper.get("abstract") or "").strip()
    abstract_block = ('<h2>摘要</h2><p>' + _e(abstract) + '</p>' if abstract else '<h2>摘要</h2><div class="gap">本地与公开来源当前未返回摘要；这是信息缺失，不代表没有论文。</div>')
    rows = [("英文原始标题", title), ("中文标题", zh or "—"), ("作者", authors or "—"), ("机构", aff or "—"), ("期刊", str(paper.get("journal") or "—")), ("发表年份/日期", str(paper.get("published_at") or "—")), ("PMID", str(paper.get("pmid") or "—")), ("PMCID", str(paper.get("pmcid") or "—")), ("DOI", str(paper.get("doi") or "—")), ("论文主键", str(paper.get("paper_id") or identifier)), ("信息状态", status), ("记录来源", "本地 Scholar" if origin == "local" else "公开外部来源（PubMed / Europe PMC / Crossref）")]
    table = '<div class="fp-table-wrap"><table class="fp-table">' + "".join('<tr><th>' + _e(k) + '</th><td>' + _e(v) + '</td></tr>' for k, v in rows) + '</table></div>'
    sim_html = ""
    try:
        sim = similar(str(paper.get("paper_id") or identifier), limit=6, include_external=False)
        items = (sim.get("local") or [])[:6]
        if items:
            sim_html = '<h2>相似论文</h2><ul>' + "".join('<li><a href="/paper?id=' + _e(str(x.get("paper_id") or x.get("pmid") or "")) + '">' + _e(str(x.get("title") or x.get("paper_id") or "")) + '</a></li>' for x in items) + '</ul>'
    except Exception as error:
        sim_html = '<h2>相似论文</h2><p class="small muted">相似论文暂不可用：' + _e(type(error).__name__) + '</p>'
    body = ('<h1>' + _e(title) + '</h1><p class="small muted">信息状态：<b>' + _e(status) + '</b> · 来源：' + _e("本地 Scholar" if origin == "local" else "公开外部来源") + '</p>'
            + '<div class="card">' + table + link_html + '</div>'
            + '<div class="card">' + abstract_block + '</div>' + sim_html
            + '<p><a href="/scholar/similar?id=' + _e(str(paper.get("paper_id") or identifier)) + '">查看相似研究 →</a></p>'
            + '<p><a href="/scholar">← 返回 Scholar</a></p>')
    return layout(title=title + " · MedRadar", body=body, active="device")
