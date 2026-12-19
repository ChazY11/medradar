"""Compact UI-oriented projection of a flagship contract (derived only; no new facts)."""
from __future__ import annotations

from typing import Any


def build_ui_payload(contract: dict[str, Any]) -> dict[str, Any]:
    E = contract.get("entities") or {}
    q = contract.get("quality_summary") or {}
    ident = contract.get("identity") or {}
    claims = contract.get("claims") or []
    claim_by_subject: dict[str, list[dict[str, Any]]] = {}
    for c in claims:
        claim_by_subject.setdefault(str(c.get("subject_id")), []).append(c)
    specs = []
    for sp in E.get("TechnicalSpecification") or []:
        specs.append({"id": sp.get("id"), "parameter": sp.get("parameter"), "parameter_group": sp.get("parameter_group"),
                      "value": sp.get("value"), "unit": sp.get("unit"), "applies_to": sp.get("applies_to"), "condition": sp.get("condition"),
                      "evidence_grade": sp.get("evidence_grade"), "status": sp.get("status"), "source_ids": sp.get("source_ids") or []})
    sources = []
    src_claims: dict[str, int] = {}
    for c in claims:
        for sid in list(dict.fromkeys(([c.get("source_id")] if c.get("source_id") else []) + list(c.get("source_ids") or []))):
            if sid: src_claims[str(sid)] = src_claims.get(str(sid), 0) + 1
    for s in E.get("SourceDocument") or []:
        sources.append({"id": s.get("id"), "title": s.get("title"), "url": s.get("url"), "publisher": s.get("publisher"),
                        "source_type": s.get("source_type"), "evidence_grade": s.get("evidence_grade"), "automation_origin": s.get("automation_origin"),
                        "claim_count": src_claims.get(str(s.get("id")), 0)})
    return {"schema": "flagship-001.ui.v1", "product_id": contract.get("product_id"), "slug": contract.get("slug"),
            "contract_version": contract.get("contract_version"), "generated_at": contract.get("generated_at"),
            "title_zh": contract.get("title_zh"), "title_en": contract.get("title_en"),
            "identity": ident,
            "identity_highlights": {"ref": ident.get("ref"), "udi_di": ident.get("udi_di"), "pma": ident.get("pma"), "product_code": ident.get("product_code")},
            "specifications": specs,
            "system_components": E.get("Component") or [],
            "clinical_trials": E.get("ClinicalTrial") or [],
            "publications": [{k: p.get(k) for k in ("id", "pmid", "title", "journal", "year", "evidence_grade", "match_level")} for p in E.get("Publication") or []],
            "recalls": E.get("Recall") or [], "safety_notices": E.get("SafetyNotice") or [],
            "patents": E.get("Patent") or [],
            "competitors": [p for p in E.get("Product") or [] if p.get("role") == "competitor"],
            "regulatory_submissions_summary": {"count": len(E.get("RegulatorySubmission") or []),
                                               "latest_decision_date": max([str(r.get("decision_date") or "") for r in E.get("RegulatorySubmission") or []] or [""]) or None},
            "research_questions": E.get("ResearchQuestion") or [], "unknowns": contract.get("unknowns") or [], "conflicts": contract.get("conflicts") or [],
            "data_quality": contract.get("data_quality") or {}, "coverage_matrix": contract.get("coverage_matrix") or [],
            "quality_summary": q, "sources": sources,
            "evidence_highlights": {k: len(v) for k, v in claim_by_subject.items()}}


__all__ = ["build_ui_payload"]
