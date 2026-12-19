"""Seed configuration validation."""
from __future__ import annotations

from typing import Any

from .contract import ALLOWED_PREDICATES


def validate_seed(seed: dict[str, Any]) -> dict[str, Any]:
    errors: list[str] = []; warnings: list[str] = []
    slug = seed.get("slug"); pid = seed.get("product_id")
    if not slug: errors.append("missing slug")
    if not pid: errors.append("missing product_id")
    ident = seed.get("identity")
    if not isinstance(ident, dict): errors.append("missing identity object"); ident = {}
    for k in ("manufacturer", "brand", "family", "product"):
        if not ident.get(k): warnings.append(f"identity.{k} missing")
    anchors = {k: str(ident.get(k)) for k in ("ref", "udi_di", "pma") if ident.get(k)}
    if not anchors: errors.append("identity has no ref/udi_di/pma anchor")
    acc = seed.get("acceptance") or {}
    req = acc.get("required_identifiers") or {}
    for k, v in req.items():
        if str(v) != str(ident.get(k)):
            errors.append(f"acceptance.required_identifiers.{k}={v} != identity.{k}={ident.get(k)}")
    for rel in acc.get("required_relations") or []:
        if rel not in ALLOWED_PREDICATES: errors.append(f"acceptance required relation not allowed: {rel}")
    seen = set()
    for v in seed.get("other_observed_variants") or []:
        ref = str(v.get("ref") or ""); di = str(v.get("udi_di") or "")
        if not ref and not di: errors.append("other_observed_variants entry lacks ref/udi_di")
        if ref and ref.casefold() == str(ident.get("ref") or "").casefold(): errors.append(f"other_observed_variants repeats target ref {ref}")
        if di and di == str(ident.get("udi_di") or ""): errors.append(f"other_observed_variants repeats target udi_di {di}")
        if ref and ref.casefold() in seen: warnings.append(f"duplicate other variant ref {ref}")
        if ref: seen.add(ref.casefold())
    return {"slug": slug, "product_id": pid, "ok": not errors, "errors": errors, "warnings": warnings}


__all__ = ["validate_seed"]
