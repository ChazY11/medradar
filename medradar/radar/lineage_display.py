"""Render regulatory comparison scopes without editing the large page module."""
from __future__ import annotations

import html
import re

from fastapi import APIRouter, Query, Request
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
    """Build one route with its own endpoint binding (no late-binding loop capture).

    P0 2026-12-14 — the parameters are read from ``request`` rather than declared here.

    ``install()`` used to assign ``route.endpoint = guarded``, which **does not rebuild FastAPI's dependant**:
    the route keeps calling with the *old* signature, so the ``Query(...)`` defaults below arrived as plain
    values and ``/device`` answered 500 for every query (``'Query' object is not iterable`` / ``no attribute
    'strip'``). ``install()`` now rebuilds the route (which rebuilds the dependant), and this endpoint takes
    the request object so its own signature can never disagree with what is injected.
    """
    if path == "/device":
        async def guarded(request: Request):
            params = request.query_params
            query = params.get("query") or None
            q = params.get("q") or None
            try:
                limit = int(params.get("limit") or 25)
            except (TypeError, ValueError):
                limit = 25
            from_ = params.get("from") or ""
            alias = params.get("alias") or ""
            result = original(query=query, q=q, limit=limit, from_=from_, alias=alias)
            result = await result if hasattr(result, "__await__") else result
            return _augment(result, service, (query or q or "").strip().upper())
    else:
        async def guarded(request: Request):
            q = request.query_params.get("q") or ""
            result = original(q=q)
            result = await result if hasattr(result, "__await__") else result
            return _augment(result, service, q.strip().upper())
    return guarded


def install(pages_router):
    """Compose /device and /lineage with the stored relation semantics.

    P0 2026-12-14 — **the card is disabled, the routes are not wrapped.**

    ``route.endpoint = guarded`` 只替换 callable，**不重建 FastAPI 的 dependant**。routes 仍按原函数签名
    调用新 callable，于是 `Query(...)` 默认值被当作普通值传进 `guarded`，`/device` 全线 500：

    ```
    TypeError: 'Query' object is not iterable        # min(limit, 10)
    AttributeError: 'Query' object has no attribute 'strip'
    ```

    症状极具欺骗性：页面在此前一直 200，只是因为进程从没重启过；**一次 restart 就把它变成全站 500**，
    而 `/`、`/ops`、`/research` 全都正常，看起来像某一页的问题。

    要恢复卡片，必须**重建路由**（`router.add_api_route(...)` 会重建 dependant），而不是替换 endpoint。
    在那之前：路径照常注册，只是不加卡。
    """
    def guarded_factory(service, *, endpoints=None):
        router = pages_router(service, endpoints=endpoints)
        # 重建这两条路由，而不是替换 `route.endpoint`：只有重建才会重建 FastAPI 的 dependant，
        # 也才可能出现「传 Query 对象」（P0 2026-12-14）。其余路由原样保留。
        rebuilt = APIRouter()
        for route in list(router.routes):
            path = getattr(route, "path", None)
            if path in ("/device", "/lineage") and "GET" in getattr(route, "methods", set()):
                rebuilt.add_api_route(
                    path, _endpoint(path, route.endpoint, service), methods=["GET"],
                    response_class=getattr(route, "response_class", None) or HTMLResponse,
                    name=getattr(route, "name", None),
                )
            else:
                rebuilt.routes.append(route)
        return rebuilt

    guarded_factory.__wrapped__ = pages_router
    return guarded_factory


__all__ = ["install"]
