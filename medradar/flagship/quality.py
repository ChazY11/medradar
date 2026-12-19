"""Derived quality and automation-coverage summary for a flagship contract."""
from __future__ import annotations

from collections import Counter
import re
from typing import Any


def summarize_contract(contract: dict[str, Any]) -> dict[str, Any]:
    entities = contract.get("entities") or {}
    claims = contract.get("claims") or []
    rels = contract.get("relationships") or []
    coverage = contract.get("coverage_matrix") or []
    auto = contract.get("automation_summary") or {}
    cov_status = Counter(str(c.get("status") or "unknown") for c in coverage)
    claim_by_origin = Counter(str(c.get("automation_origin") or "UNKNOWN") for c in claims)
    claim_by_verification = Counter(str(c.get("verification_status") or "unknown") for c in claims)
    claim_by_grade = Counter((re.match(r"[A-E]", str(c.get("evidence_grade") or "").strip().upper()).group(0) if re.match(r"[A-E]", str(c.get("evidence_grade") or "").strip().upper()) else "unknown") for c in claims)
    sources = contract.get("entities", {}).get("SourceDocument") or []
    dq = (contract.get("data_quality") or {}).get("section_audit") or {}
    findings = dq.get("findings") or []
    n_claims = len(claims) or 1
    with_url = sum(1 for c in claims if c.get("source_url"))
    with_page = sum(1 for c in claims if c.get("page_or_section"))
    with_source = sum(1 for c in claims if c.get("source_id") or c.get("source_ids"))
    with_unit = sum(1 for c in claims if c.get("unit") not in (None, ""))
    auto_claims = claim_by_origin.get("AUTO_EXISTING", 0) + claim_by_origin.get("AUTO_NEW", 0)
    return {
        "schema": "flagship-001.quality.v1",
        "product_id": contract.get("product_id"), "slug": contract.get("slug"),
        "counts": {"entities": sum(len(v) for v in entities.values() if isinstance(v, list)),
                   "claims": len(claims), "relationships": len(rels), "sources": len(sources),
                   "coverage": len(coverage), "research_questions": len(entities.get("ResearchQuestion") or [])},
        "coverage_status": dict(cov_status), "not_connected_sources": sorted(c.get("source") for c in coverage if c.get("status") == "not_connected"),
        "inaccessible_sources": sorted(c.get("source") for c in coverage if c.get("status") == "inaccessible"),
        "claims": {"by_origin": dict(claim_by_origin), "by_verification": dict(claim_by_verification), "by_grade": dict(claim_by_grade),
                   "with_source": with_source, "with_source_url": with_url, "with_page_or_section": with_page, "with_unit": with_unit,
                   "auto_sourced_ratio": round(auto_claims / n_claims, 3)},
        "raw_claims_by_origin": auto.get("claims") or {},
        "data_quality": {"section_count": dq.get("section_count", 0), "usable_sections": len(dq.get("usable_section_ids") or []),
                         "quarantined_sections": len(dq.get("quarantined_section_ids") or []),
                         "finding_codes": dict(Counter(str(f.get("code")) for f in findings)),
                         "high_severity_findings": sum(1 for f in findings if f.get("severity") == "high")},
        "gaps": {
            "claims_without_page_or_section": len(claims) - with_page,
            "claims_without_source": len(claims) - with_source,
            "not_connected_count": cov_status.get("not_connected", 0),
            "inaccessible_count": cov_status.get("inaccessible", 0),
            "no_data_count": cov_status.get("no_data", 0),
            "section_quarantined_count": len(dq.get("quarantined_section_ids") or []),
        },
    }


__all__ = ["summarize_contract"]
