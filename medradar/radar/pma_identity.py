"""Exact PMA identity guard for the existing device-page route.

PMA and PMA supplement identifiers are regulatory records, not model substrings. The middleware
answers only that narrow query shape and passes every other request through unchanged. Rendering,
FDA evidence and company links stay in the existing device components; there is no second search.
"""
from __future__ import annotations

import html
import re
import sqlite3
from pathlib import Path
from typing import Any

from fastapi import Query
from fastapi.responses import HTMLResponse

from .device_view import (
    DeviceRef, DeviceTimeline, GAP_NOT_IN_INDEX, official_documents, summarise_document,
)
from .pages import device_dossier, layout
from .reference import UdiReference

PMA_QUERY = re.compile(r"^([NP]\d{5,6})(?:(?::|/)(S?\d{1,4}))?$", re.IGNORECASE)


def pma_parts(value: str) -> tuple[str, str | None] | None:
    match = PMA_QUERY.fullmatch(str(value or "").strip())
    if match is None:
        return None
    base = match.group(1).upper()
    supplement = match.group(2)
    if supplement is None:
        return base, None
    supplement = supplement.upper()
    return base, supplement if supplement.startswith("S") else "S" + supplement


def _rows(reference: UdiReference, base: str, supplement: str | None):
    if supplement is None:
        return reference.conn.execute(
            "SELECT * FROM pma_approval WHERE UPPER(pma_number) = ? "
            "ORDER BY CASE WHEN COALESCE(supplement_number, '') = '' THEN 0 ELSE 1 END, "
            "decision_date DESC LIMIT 1", (base,),
        ).fetchall()
    return reference.conn.execute(
        "SELECT * FROM pma_approval WHERE UPPER(pma_number) = ? "
        "AND UPPER(COALESCE(supplement_number, '')) IN (?, ?) "
        "ORDER BY decision_date DESC LIMIT 1", (base, supplement, supplement[1:]),
    ).fetchall()


def _ref(reference: UdiReference, base: str, supplement: str | None) -> DeviceRef | None:
    rows = _rows(reference, base, supplement)
    if not rows:
        return None
    row = rows[0]
    product_code = str(row["product_code"] or "").strip()
    return DeviceRef(
        device_key=f"pma:{base}" + (f":{supplement}" if supplement else ""),
        di=None,
        brand_name=row["trade_name"] or row["generic_name"] or base,
        version_or_model=None,
        catalog_number=None,
        company_name=row["applicant"],
        labeler_duns=None,
        product_codes=[product_code] if product_code else [],
        gmdn_name=row["generic_name"],
        publish_date=row["decision_date"],
        matched_by="pma_supplement" if supplement else "pma_number",
    )


def _timeline(reference: UdiReference, query: str, base: str, supplement: str | None,
              corpus_root: Path | None) -> DeviceTimeline:
    timeline = DeviceTimeline(query=query, detail_scope="first:1")
    ref = _ref(reference, base, supplement)
    if ref is not None:
        timeline.refs = [ref]
    else:
        timeline.gaps.append(GAP_NOT_IN_INDEX)
    rows = official_documents(reference, base)
    if rows:
        timeline.official[base] = rows
    if ref is not None:
        timeline.clearances[base] = summarise_document(corpus_root, base)
        if not timeline.clearances[base].sections:
            timeline.gaps.append("no_readable_summary_for_any_clearance")
    return timeline


def _source_card(base: str, supplement: str | None) -> str:
    identifier = base + (":" + supplement if supplement else "")
    url = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=" + base
    version = f" · 补充号 {html.escape(supplement)}" if supplement else ""
    return (
        '<div class="card" style="margin:16px 0;padding:10px 12px">'
        f'<b>PMA {html.escape(identifier)}</b>{version} · '
        f'<a href="{url}" rel="noopener noreferrer" target="_blank">FDA 原始审批记录</a>'
        '<div class="small muted">身份来自本地 PMA 审批表；PMA 本身不证明任何 UDI 映射。'
        '未使用型号包含匹配，也未把其他器械的型号当作这个编号。</div></div>'
    )


def _miss(query: str, timeline: DeviceTimeline, error: str = "") -> str:
    from .pages import _official_and_direct_html

    explanation = (
        f'<div class="gap"><b>「{html.escape(query)}」是 PMA 编号，但本地 PMA 审批记录查询失败。</b>'
        f'{html.escape(error)}</div>' if error else
        f'<div class="gap"><b>「{html.escape(query)}」是 PMA 编号，但本地 PMA 审批记录没有这个号码。</b>'
        '这不代表 FDA 从未发出过它，只说明它不在本次镜像中。</div>'
    )
    body = (
        f'<h1>没有找到「{html.escape(query)}」</h1>'
        '<p class="lede">已按 PMA / PMA 补充号精确查询；未使用型号、品牌或公司名包含回退。</p>'
        + explanation + _official_and_direct_html(timeline)
    )
    return layout(title="没有找到 · MedRadar", body=body, active="device")


def render(service, query: str) -> HTMLResponse:
    """Render one PMA query, or raise no exception that could select another device."""
    base, supplement = pma_parts(query) or (query, None)
    reference = UdiReference(str(service.paths.reference))
    error = ""
    try:
        corpus = service.paths.corpus
        timeline = _timeline(reference, query, base, supplement,
                             corpus if corpus.is_dir() else None)
    except sqlite3.Error as exc:
        timeline = DeviceTimeline(query=query, refs=[], gaps=["lookup_failed"])
        error = f"{type(exc).__name__}: {exc}"
    finally:
        reference.close()
    if timeline.refs:
        body = device_dossier(timeline, query=query)
        body = body.replace("</body>", _source_card(base, supplement) + "</body>", 1)
    else:
        body = _miss(query, timeline, error)
    return HTMLResponse(body)


def middleware(service):
    """Return an HTTP middleware bound to the same RadarService used by the page router."""
    async def guard(request, call_next):
        if request.url.path != "/device":
            return await call_next(request)
        query = request.query_params.get("query") or request.query_params.get("q") or ""
        if pma_parts(query) is None:
            return await call_next(request)
        return render(service, query)

    return guard


def install(pages_router):
    """Compose the existing page factory with one exact-PMA route, preserving its endpoint.

    This is route composition, not a second application. The new first route handles only PMA
    input; all other parameters are delegated to the original endpoint object unchanged.
    """
    def guarded_factory(service, *, endpoints=None):
        router = pages_router(service, endpoints=endpoints)
        for route in list(router.routes):
            if getattr(route, "path", None) != "/device" or "GET" not in getattr(route, "methods", set()):
                continue
            original = route.endpoint

            async def guarded(
                query: str | None = Query(None, max_length=120),
                q: str | None = Query(None, max_length=120),
                limit: int = Query(25, ge=1, le=100),
                from_: str = Query("", alias="from", max_length=16),
                alias: str = Query("", max_length=40),
            ):
                text = query or q or ""
                if pma_parts(text) is None:
                    import inspect

                    # Direct endpoint calls do not materialise Query defaults. Preserve only
                    # values actually supplied by the client instead of passing Query objects on.
                    kwargs = {"limit": limit}
                    if query is not None:
                        kwargs["query"] = query
                    if q is not None:
                        kwargs["q"] = q
                    if isinstance(from_, str):
                        kwargs["from_"] = from_
                    if isinstance(alias, str):
                        kwargs["alias"] = alias
                    result = original(**kwargs)
                    return await result if inspect.isawaitable(result) else result
                return render(service, text)

            router.add_api_route("/device", guarded, methods=["GET"], response_class=HTMLResponse)
            router.routes.insert(0, router.routes.pop())
            break
        return router

    return guarded_factory


__all__ = ["install", "middleware", "pma_parts"]
