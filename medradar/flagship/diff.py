"""Structural change detection between two flagship contracts."""
from __future__ import annotations

from typing import Any


def diff_contracts(old: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(old, dict):
        return {"schema": "flagship-001.diff.v1", "change_type": "created", "entities_added": {}, "entities_removed": {}, "entities_changed": {},
                "claims_added": len(new.get("claims") or []), "claims_removed": 0, "claims_changed": 0,
                "relationships_added": len(new.get("relationships") or []), "relationships_removed": 0, "relationships_changed": 0,
                "coverage_changed": len(new.get("coverage_matrix") or []), "data_quality_findings": len(((new.get("data_quality") or {}).get("section_audit") or {}).get("findings") or [])}
    def index(items: list[dict[str, Any]], key: str = "id") -> dict[str, dict[str, Any]]:
        return {str(x.get(key)): x for x in items or [] if isinstance(x, dict) and x.get(key)}
    added: dict[str, list[str]] = {}; removed: dict[str, list[str]] = {}; changed: dict[str, list[str]] = {}
    old_e = old.get("entities") or {}; new_e = new.get("entities") or {}
    for kind in sorted(set(old_e) | set(new_e)):
        oi = index(old_e.get(kind) or []); ni = index(new_e.get(kind) or [])
        a = sorted(set(ni) - set(oi)); r = sorted(set(oi) - set(ni)); ch = sorted(k for k in set(oi) & set(ni) if oi[k] != ni[k])
        if a: added[kind] = a
        if r: removed[kind] = r
        if ch: changed[kind] = ch
    def claim_key(c: dict[str, Any]) -> str: return "claim_id"
    oc = index(old.get("claims") or [], "claim_id"); nc = index(new.get("claims") or [], "claim_id")
    orl = index(old.get("relationships") or [], "id"); nrl = index(new.get("relationships") or [], "id")
    old_cov = {str(c.get("source")): c for c in (old.get("coverage_matrix") or [])}
    new_cov = {str(c.get("source")): c for c in (new.get("coverage_matrix") or [])}
    cov_changed = sorted(k for k in set(old_cov) | set(new_cov) if old_cov.get(k) != new_cov.get(k))
    old_f = ((old.get("data_quality") or {}).get("section_audit") or {}).get("findings") or []
    new_f = ((new.get("data_quality") or {}).get("section_audit") or {}).get("findings") or []
    keyset = lambda xs: {(str(f.get("code")), str(f.get("scope"))) for f in xs}
    findings_added = sorted(keyset(new_f) - keyset(old_f)); findings_removed = sorted(keyset(old_f) - keyset(new_f))
    change_type = "unchanged" if not (added or removed or changed or set(nc) - set(oc) or set(oc) - set(nc) or
                                        [k for k in set(nc) & set(oc) if nc[k] != oc[k]] or set(nrl) - set(orl) or set(orl) - set(nrl) or
                                        [k for k in set(nrl) & set(orl) if nrl[k] != orl[k]] or cov_changed or findings_added or findings_removed) else "changed"
    return {"schema": "flagship-001.diff.v1", "change_type": change_type,
            "entities_added": added, "entities_removed": removed, "entities_changed": changed,
            "claims_added": len(set(nc) - set(oc)), "claims_removed": len(set(oc) - set(nc)),
            "claims_changed": len([k for k in set(nc) & set(oc) if nc[k] != oc[k]]),
            "relationships_added": len(set(nrl) - set(orl)), "relationships_removed": len(set(orl) - set(nrl)),
            "relationships_changed": len([k for k in set(nrl) & set(orl) if nrl[k] != orl[k]]),
            "coverage_changed": len(cov_changed), "coverage_changed_sources": cov_changed,
            "data_quality_findings_added": [list(x) for x in findings_added], "data_quality_findings_removed": [list(x) for x in findings_removed]}


__all__ = ["diff_contracts"]
