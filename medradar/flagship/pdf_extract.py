"""Generic PDF page-level audit, specification-candidate extraction and claim citation matching."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

from .sections import GENERIC_TITLE_WORDS, PMA_RE, SPEC_RE

PAGE_SPEC_RE = re.compile(r"(?<![\w.])(-?\d+(?:\.\d+)?)\s*(mm|cm|French|F|in|inch|°C|degC|V|mV|W|kHz|MHz|Hz|mL|L|min|s|%|electrodes?|splines?)(?![\w])", re.I)
UNIT_PRIORITY = {"mm": 0, "cm": 1, "french": 2, "f": 2, "°c": 3, "degc": 3, "in": 4, "inch": 4, "khz": 5, "mhz": 6, "hz": 7, "v": 8, "mv": 9, "w": 10, "ml": 11, "l": 12, "min": 13, "electrode": 14, "electrodes": 14, "spline": 15, "splines": 15, "s": 20, "%": 30}


def _title_tokens(title: str) -> list[str]:
    out = []
    for tok in re.findall(r"[A-Z][A-Z0-9-]{3,}", str(title or "").upper()):
        if tok not in GENERIC_TITLE_WORDS and not tok.isdigit() and tok not in out:
            out.append(tok)
    return out[:20]


def audit_pages(pages: list[tuple[int, str]], *, document: dict[str, Any]) -> dict[str, Any]:
    pma = (PMA_RE.search(str(document.get("product_id") or "").upper()) or [None])[0] if document.get("product_id") else None
    title_tokens = _title_tokens(document.get("title") or "")
    rows = []
    for page_no, text in pages:
        u = text.upper()
        codes = sorted(set(PMA_RE.findall(u)))
        mismatches = [c for c in codes if pma and c != pma]
        row = {"page": page_no, "chars": len(text), "text_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()[:16],
               "pma_codes": codes, "pma_mismatch": bool(mismatches), "product_token_hits": sum(u.count(t) for t in title_tokens),
               "excerpt": " ".join(text[:160].split())}
        rows.append(row)
    mism = [r["page"] for r in rows if r["pma_mismatch"]]
    empties = [r["page"] for r in rows if r["chars"] == 0]
    needs_ocr = [r["page"] for r in rows if r["chars"] < 20]
    return {"page_count": len(rows), "empty_pages": empties, "needs_ocr_pages": needs_ocr, "requires_ocr": bool(needs_ocr),
            "pma_mismatch_pages": mism, "pages_with_product_token": sum(1 for r in rows if r["product_token_hits"] > 0), "pages": rows,
            "document_integrity": "pma_footer_conflict" if mism else ("needs_ocr" if needs_ocr else "ok")}


def extract_spec_candidates(pages: list[tuple[int, str]], *, document: dict[str, Any], max_candidates: int = 100) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str, int]] = set()
    for page_no, text in pages:
        for m in PAGE_SPEC_RE.finditer(text):
            val = m.group(1); unit = m.group(2)
            try:
                num = abs(float(val))
            except ValueError:
                num = 0.0
            if len(val.lstrip("-").replace(".", "")) > 6 or (unit.lower() in ("f", "french", "mm", "cm", "in", "inch") and num > 10000):
                continue
            key = (val, unit.lower(), page_no)
            if key in seen: continue
            seen.add(key)
            ctx = " ".join(text[max(0, m.start() - 90):m.start()].split())[-120:]
            out.append({"value": val, "unit": unit, "context": ctx, "page": page_no, "locator": f"page:{page_no}",
                        "document_id": document.get("doc_id"), "confidence": "heuristic_unreviewed", "review_status": "unreviewed", "evidence_grade": "C"})
    out.sort(key=lambda c: (UNIT_PRIORITY.get(str(c.get("unit") or "").lower(), 25), int(c.get("page") or 0), str(c.get("value"))))
    return out[:max_candidates]


def match_claims_to_pages(claims: list[dict[str, Any]], pages: list[tuple[int, str]], *, document_label: str) -> dict[str, list[str]]:
    """Heuristic page locator: exact value (+unit when present) token match across page texts."""
    matched: dict[str, list[str]] = {}
    norm_pages = [(n, " ".join(t.split())) for n, t in pages]
    for c in claims:
        val = c.get("value"); unit = c.get("unit")
        if val is None or isinstance(val, (dict, list)): continue
        sv = str(val).strip()
        if len(sv) < 2: continue
        if unit:
            pat = re.compile(r"(?<![\w.])" + re.escape(sv) + r"\s*" + re.escape(str(unit)) + r"(?![\w])", re.I)
        else:
            pat = re.compile(r"(?<![\w.])" + re.escape(sv) + r"(?![\w])", re.I)
        hits = [n for n, t in norm_pages if pat.search(t)]
        if hits and len(hits) <= 6:
            matched[str(c.get("claim_id"))] = [f"{document_label} p.{n}" for n in hits]
    return matched


def extract_pdf(pdf_path: str, *, document: dict[str, Any], include_text: bool = False) -> dict[str, Any]:
    try:
        from pypdf import PdfReader
    except Exception as exc:
        return {"document": document, "error": f"pypdf unavailable: {exc}"}
    p = Path(pdf_path)
    if not p.is_file():
        return {"document": document, "error": "pdf_not_found"}
    raw = p.read_bytes()
    reader = PdfReader(str(p))
    pages = [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    audit = audit_pages(pages, document=document)
    specs = extract_spec_candidates(pages, document=document)
    result = {"document": {**document, "file_path_name": p.name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                           "pages": len(pages), "title_tokens": _title_tokens(document.get("title") or "")},
              "audit": audit, "spec_candidates": specs, "page_directory": audit["pages"]}
    if include_text: result["_pages_text"] = pages
    return result


__all__ = ["extract_pdf", "audit_pages", "extract_spec_candidates", "match_claims_to_pages"]
