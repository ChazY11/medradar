"""Document-section integrity audit and conservative specification extraction."""
from __future__ import annotations

import re
from typing import Any

PMA_RE = re.compile(r"\bP\d{6}\b")
SPEC_RE = re.compile(r"(?<!\w)(\d+(?:\.\d+)?)\s*(mm|cm|French|F|in|inch|°C|degC|V|mV|W|kHz|MHz|Hz|mL|L|min|s|%)(?!\w)", re.I)
GENERIC_TITLE_WORDS = {"PULSED", "FIELD", "ABLATION", "SYSTEM", "CATHETER", "CONNECTION", "CABLE", "DEVICE", "PATIENT", "MONITOR", "SHEATH", "VALVE", "DELIVERY", "LOADING", "STABILIZER", "SYSTEMS"}


def _doc_pma(document: dict[str, Any]) -> str | None:
    raw = str(document.get("product_id") or "").upper()
    m = PMA_RE.search(raw)
    return m.group(0) if m else None


def _title_tokens(document: dict[str, Any]) -> list[str]:
    title = str(document.get("title") or "").upper()
    out = []
    for tok in re.findall(r"[A-Z][A-Z0-9-]{3,}", title):
        if tok not in GENERIC_TITLE_WORDS and not tok.isdigit() and tok not in out:
            out.append(tok)
    return out[:20]


def _section_meta(document: dict[str, Any], section: dict[str, Any]) -> dict[str, Any]:
    body = section.get("body") if isinstance(section.get("body"), str) else None
    if body is not None:
        chars = body.upper()
        codes = sorted(set(PMA_RE.findall(chars)))
        hits = {t: chars.count(t) for t in _title_tokens(document)}
        opening = " ".join(body[:180].split())
        return {"section_id": section.get("section_id"), "section_name": section.get("section_name"), "heading_text": section.get("heading_text"),
                "char_start": section.get("char_start"), "char_end": section.get("char_end"), "body_len": len(body),
                "pma_codes_found": codes, "product_token_hits": hits, "opening_excerpt": opening}
    # snapshot metadata already computed remotely (no full body committed)
    return {"section_id": section.get("section_id"), "section_name": section.get("section_name"), "heading_text": section.get("heading_text"),
            "char_start": section.get("char_start"), "char_end": section.get("char_end"), "body_len": int(section.get("body_len") or 0),
            "pma_codes_found": list(section.get("pma_codes_found") or []),
            "product_token_hits": dict(section.get("product_token_hits") or {}),
            "opening_excerpt": str(section.get("opening_excerpt") or "")}


def audit_document_sections(reference: dict[str, Any]) -> dict[str, Any]:
    """Audit fda_document_section rows against the parent document identity.

    A section is quarantined (usable=false) when empty, naming a different PMA number than the
    parent document, missing all product title tokens, or when its opening looks like another
    device's description while the product token appears later (mixed extraction suspicion).
    """
    docs = {str(d.get("document_id")): d for d in (reference.get("fda_document") or []) if isinstance(d, dict)}
    sec_block = reference.get("fda_document_sections") or {}
    sections = sec_block.get("sections") if isinstance(sec_block, dict) else None
    if not isinstance(sections, list) or not sections:
        return {"section_count": 0, "usable_section_ids": [], "quarantined_section_ids": [], "documents": [], "findings": [], "sections": [], "extracted_spec_candidates": []}
    by_doc: dict[str, list[dict[str, Any]]] = {}
    for s in sections:
        by_doc.setdefault(str(s.get("document_id") or sec_block.get("document_id") or (sec_block.get("document") or {}).get("document_id") or "unknown"), []).append(s)
    findings: list[dict[str, Any]] = []; out_sections: list[dict[str, Any]] = []; usable: list[Any] = []; quarantined: list[Any] = []
    for doc_id, doc_sections in by_doc.items():
        doc = docs.get(doc_id) or (sec_block.get("document") if isinstance(sec_block.get("document"), dict) else {})
        pma = _doc_pma(doc or {})
        title_tokens = _title_tokens(doc or {})
        for s in doc_sections:
            meta = _section_meta(doc or {}, s)
            if isinstance(s.get("body"), str): meta["_body"] = s["body"]
            codes = meta["pma_codes_found"]
            mismatches = [c for c in codes if pma and c != pma]
            hits = meta["product_token_hits"]; total_hits = sum(v for v in hits.values() if isinstance(v, int))
            opening_upper = str(meta.get("opening_excerpt") or "").upper()
            opening_has_title = any(t in opening_upper for t in title_tokens) if title_tokens else True
            flags: list[str] = []
            if meta["body_len"] <= 0: flags.append("empty_body")
            if mismatches: flags.append("pma_code_mismatch")
            if title_tokens and total_hits == 0: flags.append("product_name_absent")
            if meta["body_len"] > 0 and title_tokens and total_hits > 0 and not opening_has_title and re.search(r"\b(CATHETER|SYSTEM|DEVICE|VALVE|MONITOR|SHEATH)\b", opening_upper):
                flags.append("mixed_content_suspected")
            is_usable = not flags
            meta.update({"document_id": doc.get("document_id", doc_id), "document_product_id": pma, "document_title": doc.get("title"),
                         "pma_mismatches": mismatches, "flags": flags, "usable": is_usable})
            out_sections.append(meta)
            if is_usable: usable.append(meta.get("section_id"))
            else: quarantined.append(meta.get("section_id"))
            for flag in flags:
                severity = "high" if flag == "pma_code_mismatch" else ("medium" if flag in ("empty_body", "mixed_content_suspected") else "low")
                findings.append({"code": f"section_{flag}", "severity": severity, "scope": f"fda_document_section:{doc_id}:{meta.get('section_id')}",
                                 "message": f"{doc.get('product_id') or doc_id} section {meta.get('section_id')} ({meta.get('section_name')}): {flag}; mismatched_pma={mismatches}",
                                 "source": "reference_slim.fda_document_section", "usable_for_claims": is_usable})
    # extract candidates only from usable sections that carry body text
    extracted: list[dict[str, Any]] = []
    for s in out_sections:
        if not s.get("usable"): continue
        body = s.get("_body")
        if not isinstance(body, str): continue
        for m in SPEC_RE.finditer(body):
            ctx = " ".join(body[max(0, m.start()-90):m.start()].split())[-120:]
            extracted.append({"value": m.group(1), "unit": m.group(2), "context": ctx, "locator": f"section_id:{s.get('section_id')};section:{s.get('section_name')} chars:{s.get('char_start')}-{s.get('char_end')}",
                              "section_id": s.get("section_id"), "confidence": "heuristic_unreviewed", "review_status": "unreviewed", "evidence_grade": "C"})
    return {"section_count": len(out_sections), "usable_section_ids": usable, "quarantined_section_ids": quarantined,
            "documents": [{"document_id": k, "product_id": (docs.get(k) or {}).get("product_id"), "sections": len(v)} for k, v in by_doc.items()],
            "findings": findings, "sections": [{k: v for k, v in s.items() if k != "_body"} for s in out_sections], "extracted_spec_candidates": extracted}


__all__ = ["audit_document_sections", "SPEC_RE", "PMA_RE"]
