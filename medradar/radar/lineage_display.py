"""Render regulatory comparison scopes without editing the large page module."""
from __future__ import annotations

import html
import re

from fastapi import Query
from fastapi.responses import HTMLResponse

from . import lineage

_K = re.compile(r"^K\d{6}$", re.IGNORECASE)
_LABELS = {
    lineage.REGULATORY_PREDICATE: "监管等同性对照（不自动等于技术前代）",
    lineage.EXTERNAL_MEASUREMENT_PREDICATE: "外接测量对照（不等于整机前代）",
    lineage.INDEXED_ASSOCIATION: "仅索引关联（未经正文确认）",
}


def _card(connection, subject: str) -> str:
    rows = lineage.predecessors(connection, subject)
    if not rows:
        return ""
    items = []
    for row in rows:
        predicate = str(row.get("predicate_k") or "")
        relation = str(row.get("relation_type") or lineage.REGULATORY_PREDICATE)
        label = _LABELS.get(relation, _LABELS[lineage.REGULATORY_PREDICATE])
        evidence = " ".join(str(row.get("evidence") or "").split())[:360]
        section = str(row.get("section_name") or "")
        url = "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=" + predicate
        items.append(
            '<div style="margin:8px 0;padding:10px 12px;border-left:3px solid var(--accent)">'
            f'<b>{html.escape(label)}</b> · '
            f'<a href="{url}" rel="noopener noreferrer" target="_blank">{html.escape(predicate)}</a>'
            f'<div class="small muted">章节：{html.escape(section)}</div>'
            + (f'<div class="small">原文：{html.escape(evidence)}</div>' if evidence else
               '<div class="small muted">没有正文证据可逐字核对。</div>')
            + '</div>'
        )
    return (
        '<div class="card" style="margin:16px 0;padding:12px 14px">'
        '<h3>监管关系（不是技术前代）</h3>'
        '<p class="small muted">每条都保留 FDA 原件与提取语境；索引关联不冒充正文主张，'
        '外接测量不冒充整机演进。</p>' + "".join(items) + '</div>'
    )


def _augment(response, service, subject: str):
    if not isinstance(response, HTMLResponse) or not _K.fullmatch(subject):
        return response
    connection = lineage.connect(str(service.paths.reference))
    try:
        card = _card(connection, subject.upper())
    finally:
        connection.close()
    if not card:
        return response
    body = response.body.decode(response.charset or "utf-8")
    return HTMLResponse(body.replace("</body>", card + "</body>", 1))


def _endpoint(path: str, original, service):
    """Build one route with its own endpoint binding (no late-binding loop capture)."""
    if path == "/device":
        async def guarded(
            query: str | None = Query(None, max_length=120),
            q: str | None = Query(None, max_length=120),
            limit: int = Query(25, ge=1, le=100),
            from_: str = Query("", alias="from", max_length=16),
            alias: str = Query("", max_length=40),
        ):
            query = query if isinstance(query, str) else ""
            q = q if isinstance(q, str) else ""
            limit = limit if isinstance(limit, int) else 25
            from_ = from_ if isinstance(from_, str) else ""
            alias = alias if isinstance(alias, str) else ""
            result = original(query=query, q=q, limit=limit, from_=from_, alias=alias)
            result = await result if hasattr(result, "__await__") else result
            return _augment(result, service, (query or q or "").strip().upper())
    else:
        async def guarded(q: str = Query("", max_length=12)):
            result = original(q=q)
            result = await result if hasattr(result, "__await__") else result
            return _augment(result, service, q.strip().upper())
    return guarded


def install(pages_router):
    """Compose /device and /lineage with the stored relation semantics."""
    def guarded_factory(service, *, endpoints=None):
        router = pages_router(service, endpoints=endpoints)
        for route in list(router.routes):
            path = getattr(route, "path", None)
            if path not in ("/device", "/lineage") or "GET" not in getattr(route, "methods", set()):
                continue
            guarded = _endpoint(path, route.endpoint, service)
            # Each existing route keeps its exact path; only its callable changes.
            route.endpoint = guarded
        return router

    guarded_factory.__wrapped__ = pages_router
    return guarded_factory


__all__ = ["install"]
