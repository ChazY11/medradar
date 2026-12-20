"""FastAPI surface for MedRadar Scholar (/api/scholar)."""
from __future__ import annotations

from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

from .scholar import external_paper, index_stats, paper_detail, search, similar

router = APIRouter(prefix="/api/scholar", tags=["scholar"])


def _overall(status: dict) -> str:
    vals = list(status.values())
    if vals and all(v == "ok" for v in vals):
        return "ok"
    if any(v == "ok" for v in vals):
        return "partial"
    return "error"


@router.get("/search")
def scholar_search(
    q: str = Query(..., min_length=1, max_length=500),
    limit: int = Query(20, ge=1, le=50),
    scope: str = Query("local", pattern="^(local|external|both)$"),
    sort: str = Query("relevance", pattern="^(relevance|date|citations)$"),
    offset: int = Query(0, ge=0, le=500),
):
    try:
        fetch_limit = min(100, offset + limit)
        body = search(q, limit=fetch_limit, scope=scope, sort=sort)
        all_results = body.get("results") or []
        body["results"] = all_results[offset:offset + limit]
        body["offset"] = offset
        body["limit"] = limit
        body["next_offset"] = (offset + limit) if (offset + limit) < int(body.get("total") or len(all_results)) else None
    except FileNotFoundError as exc:
        return JSONResponse(status_code=503, content={"status": "error", "error": "local_index_missing", "detail": str(exc), "query": q})
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=500, content={"status": "error", "error": f"{type(exc).__name__}: {exc}", "query": q})
    body["overall_status"] = _overall(body.get("status") or {})
    return body


@router.get("/paper")
def scholar_paper(id: str = Query(..., min_length=1, max_length=200), scope: str = Query("auto", pattern="^(local|external|both|auto)$")):
    try:
        row = paper_detail(id)
    except FileNotFoundError as exc:
        return JSONResponse(status_code=503, content={"status": "error", "error": "local_index_missing", "detail": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=500, content={"status": "error", "error": f"{type(exc).__name__}: {exc}"})
    if row:
        return {"status": "ok", "scope": "local", "paper": row}
    if scope == "local":
        return JSONResponse(status_code=404, content={"status": "not_found", "scope": "local", "error": "not_in_local_index", "query": id,
                                                        "note": "本地索引未收录；可显式使用 scope=external 或 /api/scholar/search?scope=external 查询公开来源"})
    try:
        detail = external_paper(id)
        if detail.get("paper"):
            return {"status": "ok", "scope": scope, "paper": detail["paper"], "origin": "external", "sources": detail.get("sources")}
        res = search(id, limit=5, scope="both")
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=502, content={"status": "error", "error": f"{type(exc).__name__}: {exc}"})
    return {"status": res.get("overall_status", "partial"), "scope": scope, "paper": None, "search": res}


@router.get("/similar")
def scholar_similar(id: str = Query(..., min_length=1, max_length=200), limit: int = Query(20, ge=1, le=50),
                    include_external: bool = Query(True)):
    try:
        body = similar(id, limit=limit, include_external=include_external)
    except FileNotFoundError as exc:
        return JSONResponse(status_code=503, content={"status": "error", "error": "local_index_missing", "detail": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=500, content={"status": "error", "error": f"{type(exc).__name__}: {exc}"})
    body["overall_status"] = _overall(body.get("status") or {})
    return body


@router.get("/relations")
def scholar_relations(id: str = Query(..., min_length=1, max_length=200), limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0, le=500), include_external: bool = Query(True)):
    from .scholar_relations import relations
    try:
        body = relations(id, limit=limit, offset=offset, include_external=include_external)
    except FileNotFoundError as exc:
        return JSONResponse(status_code=503, content={"status": "error", "error": "local_index_missing", "detail": str(exc)})
    except Exception as exc:  # noqa: BLE001
        return JSONResponse(status_code=500, content={"status": "error", "error": f"{type(exc).__name__}: {exc}"})
    return body


@router.get("/stats")
def scholar_stats():
    stats = index_stats()
    return {"status": "ok" if "error" not in stats else "error", "index": stats}


@router.get("/health")
def scholar_health():
    from .scholar_external import source_health
    stats = index_stats()
    local_ok = "error" not in stats
    ext = source_health()
    return {"status": "ok" if local_ok else "degraded", "local_index": {"status": "ok" if local_ok else "error", "stats": stats}, "external": ext}
