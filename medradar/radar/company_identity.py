"""Resolve OCR-damaged company links only against the FDA legal-name index.

No parent/brand inference is allowed. A damaged query is redirected only when exactly one legal
entity has the same compact identifier; ambiguous or unknown strings keep the original route.
"""
from __future__ import annotations

import re
import urllib.parse

from fastapi import Query
from fastapi.responses import HTMLResponse, RedirectResponse

from .reference import UdiReference

_PREFIX = re.compile(r"^.{0,4}name and address:\s*", re.IGNORECASE)


def _key(value: str) -> str:
    text = _PREFIX.sub("", str(value or "").strip())
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def canonical_company(reference: UdiReference, query: str) -> str:
    target = _key(query)
    if not target:
        return ""
    try:
        rows = reference.conn.execute("SELECT company_name FROM udi_company").fetchall()
    except Exception:  # noqa: BLE001 - a slim fixture/store may not have the company projection
        rows = reference.conn.execute("SELECT DISTINCT company_name FROM udi_device").fetchall()
    matches = [str(row[0]) for row in rows if row[0] and _key(str(row[0])) == target]
    return matches[0] if len(matches) == 1 else ""


def install(pages_router):
    """Add a conservative /company identity guard and leave every other endpoint alone."""
    def guarded_factory(service, *, endpoints=None):
        router = pages_router(service, endpoints=endpoints)
        for route in list(router.routes):
            if getattr(route, "path", None) != "/company" or "GET" not in getattr(route, "methods", set()):
                continue
            original = route.endpoint

            async def guarded(
                q: str | None = Query(None, max_length=120),
                alias: str = Query("", max_length=40),
                duns: str = Query("", max_length=20),
            ):
                if q:
                    reference = UdiReference(str(service.paths.reference))
                    try:
                        canonical = canonical_company(reference, q)
                    finally:
                        reference.close()
                    if canonical and canonical != q:
                        target = "/company?" + urllib.parse.urlencode({"q": canonical})
                        return RedirectResponse(target, status_code=307)
                result = original(q=q, alias=alias, duns=duns)
                import inspect

                return await result if inspect.isawaitable(result) else result

            # Replace only the callable; the exact route manifest stays unchanged.
            route.endpoint = guarded
            break
        return router

    guarded_factory.__wrapped__ = pages_router
    return guarded_factory


__all__ = ["canonical_company", "install"]
