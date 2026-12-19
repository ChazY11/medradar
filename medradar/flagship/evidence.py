"""Evidence trace index: claim -> source -> locator -> grade/status, and reverse source->claims."""
from __future__ import annotations

from typing import Any


def build_evidence_index(contract: dict[str, Any]) -> dict[str, Any]:
    claims_out = []
    by_source: dict[str, list[str]] = {}
    by_subject: dict[str, list[str]] = {}
    sources = {str(s.get("id")): s for s in (contract.get("entities") or {}).get("SourceDocument") or [] if isinstance(s, dict)}
    for c in contract.get("claims") or []:
        cid = str(c.get("claim_id") or "")
        src_ids = list(dict.fromkeys(([c.get("source_id")] if c.get("source_id") else []) + list(c.get("source_ids") or [])))
        value = c.get("value")
        text_value = json_text(value)
        claims_out.append({"claim_id": cid, "subject_id": c.get("subject_id"), "claim_type": c.get("claim_type"),
                           "value_preview": text_value[:400], "unit": c.get("unit"), "conditions": c.get("conditions"),
                           "source_id": c.get("source_id"), "source_ids": src_ids, "source_url": c.get("source_url"),
                           "page_or_section": c.get("page_or_section"), "evidence_excerpt": c.get("evidence_excerpt"),
                           "match_method": c.get("match_method"), "evidence_grade": c.get("evidence_grade"),
                           "verification_status": c.get("verification_status"), "conflict_status": c.get("conflict_status"),
                           "automation_origin": c.get("automation_origin"), "observed_at": c.get("observed_at")})
        by_subject.setdefault(str(c.get("subject_id")), []).append(cid)
        for sid in src_ids:
            by_source.setdefault(str(sid), []).append(cid)
    source_rows = []
    for sid, s in sources.items():
        source_rows.append({"id": sid, "title": s.get("title"), "url": s.get("url"), "publisher": s.get("publisher"),
                            "source_type": s.get("source_type"), "evidence_grade": s.get("evidence_grade"),
                            "automation_origin": s.get("automation_origin"), "claim_ids": by_source.get(sid, []),
                            "claim_count": len(by_source.get(sid, []))})
    source_rows.sort(key=lambda x: x["id"])
    return {"schema": "flagship-001.evidence.v1", "product_id": contract.get("product_id"), "slug": contract.get("slug"),
            "counts": {"claims": len(claims_out), "sources": len(source_rows), "sources_with_claims": sum(1 for s in source_rows if s["claim_ids"])},
            "claims": claims_out, "sources": source_rows, "by_source": by_source, "by_subject": by_subject}


def json_text(value: Any) -> str:
    import json
    if isinstance(value, str): return value
    try: return json.dumps(value, ensure_ascii=False, default=str)
    except Exception: return str(value)


__all__ = ["build_evidence_index", "json_text"]
