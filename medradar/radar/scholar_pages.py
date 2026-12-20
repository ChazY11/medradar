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


def _status_badges(status: dict) -> str:
    bits = []
    for name, value in (status or {}).items():
        cls = "ok" if value == "ok" else "warn"
        label = "正常" if value == "ok" else ("部分/不可用" if value else "未知")
        bits.append(f'<span class="small" style="display:inline-block;margin:2px 6px 2px 0;padding:2px 7px;border:1px solid #cbd5e1;border-radius:999px">{_e(name)}: {_e(label)}</span>')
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
    head += f'<p class="small muted">范围：{_e(scope)} · 排序：{_e(sort)} · 命中 {int(result.get("total") or 0):,} 篇 · 本地 {int(result.get("local_total", result.get("total") or 0) or 0):,} 篇 · 耗时约 {result.get("timing_ms", "—")} ms · 状态：{_e(overall)}</p>'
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
        reasons = "；".join(str(x) for x in (r.get("match_reasons") or [])[:4])
        cards.append(f'''<div class="card" style="margin:12px 0">
<div><a href="{_e(link)}"><b>{_e(r.get("title") or "(无标题)")}</b></a></div>
<p class="small muted">{_e(r.get("journal"))} · {_e(str(r.get("published_at") or "")[:10])} · 来源: {_e(r.get("origin"))} {_e(" ".join(ids))}</p>
<p class="small">摘要可用: {"是" if r.get("abstract_available") else "否"} · 全文可用: {"是" if r.get("fulltext_available") else "否"}{(" · 开放获取: 是" if r.get("open_access") else "")}</p>
<p class="small">{_e((r.get("snippet") or r.get("abstract") or "")[:360])}</p>
<p class="small muted">匹配原因：{_e(reasons or "—")}</p>
<p class="small"><a href="/scholar/similar?id={_e(pid or r.get("pmid") or r.get("doi") or "")}">查看相似论文 →</a>{" · <a href=\"" + _e(r.get("url")) + "\">外部记录</a>" if r.get("url") else ""}</p>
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
    head = f'<h1>相似论文：{_e(id)}</h1><p class="small muted">状态：{_e(_overall)} · 耗时约 {result.get("timing_ms", "—")} ms</p>'
    if paper:
        head += f'<div class="card"><p><b>{_e(paper.get("title"))}</b></p><p class="small muted">{_e(paper.get("journal"))} · {_e(str(paper.get("published_at") or "")[:10])} · PMID {_e(paper.get("pmid"))} · DOI {_e(paper.get("doi"))}</p><p class="small"><a href="/paper?id={_e(paper.get("paper_id"))}">打开本地论文页 →</a></p></div>'
    ext = (result.get("external") or {}).get("pubmed_elink") or {}
    body = head + f'<div class="card"><p class="small"><b>PubMed ELink 相似论文：</b>状态 {_e(ext.get("status"))} · 去重候选 {int(ext.get("total") or 0):,} 篇 · 下方显示 {len(ext.get("results") or [])} 篇（neighbor_score 主题/引用相似，不等于产品直接证据）</p>'
    if ext.get("error"): body += f'<p class="small muted">错误：{_e(ext.get("error"))}</p>'
    body += '</div>'
    for r in ext.get("results") or []:
        body += f'<div class="card" style="margin:10px 0"><p><a href="https://pubmed.ncbi.nlm.nih.gov/{_e(r.get("pmid"))}/" target="_blank" rel="noopener"><b>{_e(r.get("title") or r.get("pmid"))}</b></a></p><p class="small muted">PMID {_e(r.get("pmid"))} · {_e(r.get("journal"))} · {_e(str(r.get("published_at") or "")[:10])} · {_e(r.get("reason"))}</p><p class="small"><a href="/paper?id={_e(r.get("pmid"))}">本地反查</a></p></div>'
    local = result.get("local") or []
    if local:
        body += f'<h2>本地相似（标题/摘要）</h2>'
        for r in local[:12]:
            body += f'<div class="card" style="margin:10px 0"><p><a href="/paper?id={_e(r.get("paper_id"))}"><b>{_e(r.get("title"))}</b></a></p><p class="small muted">{_e(r.get("journal"))} · {_e(str(r.get("published_at") or "")[:10])} · {_e(r.get("reason"))}</p></div>'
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
    body = f'<h1>论文关系：{_e(id)}</h1><p class="small muted">总体状态：{_e(r.get("overall_status"))}</p>'
    if paper:
        body += f'<div class="card"><p><b>{_e(paper.get("title"))}</b></p><p class="small muted">关联产品：{_e(", ".join(r.get("products") or []) or "—")} · 关联公司：{_e(", ".join(r.get("companies") or []) or "—")}</p></div>'
    for key, title, reason in (("citations", "引用该论文的工作", "citations"), ("references", "该论文引用的工作", "references")):
        sec = r.get(key) or {}
        body += f'<h2>{title}（{int(sec.get("total") or 0):,}）</h2><p class="small muted">来源：Europe PMC {_e(sec.get("status"))}；这是 {reason} 关系，不等于同产品证据。</p>'
        if sec.get("error"): body += f'<p class="small muted">错误：{_e(sec.get("error"))}</p>'
        for x in (sec.get("results") or [])[:limit]:
            body += f'<div class="card" style="margin:8px 0"><p><a href="{_e(x.get("url"))}" target="_blank" rel="noopener">{_e(x.get("title"))}</a></p><p class="small muted">{_e(x.get("journal"))} · {_e(x.get("published_at"))} · {_e(x.get("authors"))}</p></div>'
    for key, title in (("patents", "相关专利（本地覆盖，不等于完整专利检索）"), ("trials", "相关临床试验（本地覆盖）")):
        sec = r.get(key) or {}
        _scope = sec.get("matched_by", "none")
        _scope_zh = "产品级" if _scope == "product" else ("公司级回退" if _scope == "company" else "无匹配")
        body += f'<h2>{title}（{int(sec.get("total") or 0):,}）</h2><p class="small muted">状态：{_e(sec.get("status"))} · 匹配层级：{_e(_scope_zh)}（产品级 {sec.get("product_total", "—")} / 公司级 {sec.get("company_total", "—")}）；{_e(sec.get("note"))}</p>'
        for x in (sec.get("results") or [])[:5]:
            label = x.get("title") or x.get("nct_id"); body += f'<div class="card" style="margin:8px 0"><p><a href="{_e(x.get("url"))}" target="_blank" rel="noopener">{_e(label)}</a></p><p class="small muted">{_e(x.get("patent_date") or x.get("start_date") or "")} {_e(x.get("lead_sponsor") or x.get("organization") or "")}</p></div>'
    body += '<p class="small muted"><a href="/scholar">← 返回 Scholar 检索</a> · <a href="/scholar/similar?id=' + _e(id) + '">查看相似论文 →</a></p>'
    return HTMLResponse(layout(title=f"Scholar 论文关系 · {id[:40]} · MedRadar", body=body, active="device"))
