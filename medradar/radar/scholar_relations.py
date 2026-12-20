"""Paper relations: Europe PMC citations/references + local products/patents/trials."""
from __future__ import annotations

import os
import sqlite3
from typing import Any

from .scholar import DEFAULT_REFERENCE, paper_detail
from .scholar_external import _get_json, record_source_health
from .scholar_terms import detect_identifier


def _epmc_links(base_id: str, source: str, kind: str, limit: int, offset: int = 0) -> dict[str, Any]:
    key = "citationList" if kind == "citations" else "referenceList"
    item_key = "citation" if kind == "citations" else "reference"
    page_size = max(1, min(offset + limit, 100))
    url = f"https://www.ebi.ac.uk/europepmc/webservices/rest/{source}/{base_id}/{kind}?" + f"format=json&pageSize={page_size}"
    data = _get_json(url, timeout=8.0, attempts=1)
    rows = []
    for r in (data.get(key) or {}).get(item_key) or []:
        rid = str(r.get("id") or "")
        src = str(r.get("source") or source)
        rows.append({
            "source": "europepmc", "id": rid, "external_id": rid,
            "title": str(r.get("title") or "").strip(),
            "authors": str(r.get("authorString") or "").strip(),
            "journal": str(r.get("journalAbbreviation") or r.get("journalTitle") or "").strip(),
            "published_at": str(r.get("pubYear") or "")[:10],
            "doi": str(r.get("doi") or "") or None,
            "url": f"https://europepmc.org/article/{src}/{rid}" if rid else "",
            "relation": kind,
        })
    total = int(data.get("hitCount") or len(rows))
    window = rows[offset:offset + limit]
    return {"status": "ok", "total": total, "offset": offset, "limit": limit,
            "next_offset": (offset + limit) if (offset + len(window)) < total else None,
            "results": window, "query": url}


def _split(value: Any) -> list[str]:
    return [x.strip() for x in str(value or "").replace(";", ",").split(",") if x.strip()]


def _pick_scope(product: dict[str, Any], company: dict[str, Any]) -> dict[str, Any]:
    if product.get("total"):
        return {"total": product["total"], "results": product["results"], "matched_by": "product", "terms": product["terms"]}
    if company.get("total"):
        return {"total": company["total"], "results": company["results"], "matched_by": "company", "terms": company["terms"]}
    return {"total": 0, "results": [], "matched_by": "none", "terms": []}


def _local_links(products: list[str], companies: list[str], limit: int = 5) -> dict[str, Any]:
    note_p = "本地专利覆盖仅申请人/标题匹配，不等于完整专利检索；产品级优先，无产品词命中时才回退公司级并标注 matched_by"
    note_t = "本地试验覆盖仅申办方/标题/干预措施匹配，不代表全部临床试验；产品级优先，无产品词命中时才回退公司级并标注 matched_by"
    empty = {"patents": {"status": "not_queried", "total": 0, "results": [], "note": note_p},
             "trials": {"status": "not_queried", "total": 0, "results": [], "note": note_t}}
    if not products and not companies:
        for k in ("patents", "trials"):
            empty[k]["status"] = "no_link_term"; empty[k]["matched_by"] = "none"
        return empty
    db = os.environ.get("MEDRADAR_REFERENCE_DB") or DEFAULT_REFERENCE
    try:
        con = sqlite3.connect("file:" + db + "?mode=ro", uri=True, timeout=10); con.row_factory = sqlite3.Row
    except Exception as exc:  # noqa: BLE001
        return {"patents": {"status": "error", "total": None, "results": [], "error": f"{type(exc).__name__}: {exc}"},
                "trials": {"status": "error", "total": None, "results": [], "error": f"{type(exc).__name__}: {exc}"}}
    def pat(terms):
        if not terms: return {"total": 0, "results": [], "terms": []}
        where = " OR ".join(["(a.organization_norm LIKE ? OR UPPER(p.title) LIKE ?)"] * len(terms))
        args = []
        for t in terms: args += ["%" + t.upper() + "%", "%" + t.upper() + "%"]
        try:
            total = int(con.execute("SELECT COUNT(DISTINCT a.patent_id) FROM bulk_patent_assignee a JOIN bulk_patent p ON p.patent_id=a.patent_id WHERE (" + where + ") AND COALESCE(a.assignee_type,'applicant')<>'query_matched'", args).fetchone()[0] or 0)
            rows = con.execute("SELECT DISTINCT p.patent_id, p.title, p.patent_date, a.organization_norm FROM bulk_patent_assignee a JOIN bulk_patent p ON p.patent_id=a.patent_id WHERE (" + where + ") AND COALESCE(a.assignee_type,'applicant')<>'query_matched' ORDER BY p.patent_date DESC LIMIT ?", (*args, limit)).fetchall()
            return {"total": total, "terms": terms, "results": [{"patent_id": r["patent_id"], "title": r["title"], "patent_date": r["patent_date"], "organization": r["organization_norm"], "url": f"https://patents.google.com/patent/{r['patent_id']}"} for r in rows]}
        except Exception as exc:  # noqa: BLE001
            return {"total": None, "terms": terms, "results": [], "error": f"{type(exc).__name__}: {exc}"}
    def tri(terms):
        if not terms: return {"total": 0, "results": [], "terms": []}
        where = " OR ".join(["(lead_sponsor LIKE ? OR UPPER(title) LIKE ? OR UPPER(COALESCE(interventions,'')) LIKE ?)"] * len(terms))
        args = []
        for t in terms: args += ["%" + t + "%", "%" + t.upper() + "%", "%" + t.upper() + "%"]
        try:
            total = int(con.execute("SELECT COUNT(DISTINCT nct_id) FROM trial WHERE " + where, args).fetchone()[0] or 0)
            rows = con.execute("SELECT nct_id, MAX(title) title, MAX(lead_sponsor) lead_sponsor, MAX(status) status, MAX(start_date) start_date FROM trial WHERE " + where + " GROUP BY nct_id ORDER BY MAX(start_date) DESC LIMIT ?", (*args, limit)).fetchall()
            return {"total": total, "terms": terms, "results": [{"nct_id": r["nct_id"], "title": r["title"], "lead_sponsor": r["lead_sponsor"], "status": r["status"], "start_date": r["start_date"], "url": f"https://clinicaltrials.gov/study/{r['nct_id']}"} for r in rows]}
        except Exception as exc:  # noqa: BLE001
            return {"total": None, "terms": terms, "results": [], "error": f"{type(exc).__name__}: {exc}"}
    try:
        pp, cp = pat(products[:3]), pat(companies[:3])
        pt, ct = tri(products[:3]), tri(companies[:3])
        picked_p, picked_t = _pick_scope(pp, cp), _pick_scope(pt, ct)
        out = {
            "patents": {"status": "ok" if picked_p["matched_by"] != "none" else "no_match", **picked_p,
                        "product_total": pp["total"], "company_total": cp["total"],
                        "product_terms": pp["terms"], "company_terms": cp["terms"], "note": note_p},
            "trials": {"status": "ok" if picked_t["matched_by"] != "none" else "no_match", **picked_t,
                       "product_total": pt["total"], "company_total": ct["total"],
                       "product_terms": pt["terms"], "company_terms": ct["terms"], "note": note_t},
        }
        if pp.get("error") or cp.get("error"): out["patents"]["error"] = pp.get("error") or cp.get("error")
        if pt.get("error") or ct.get("error"): out["trials"]["error"] = pt.get("error") or ct.get("error")
        return out
    finally:
        con.close()


def relations(identifier: str, *, limit: int = 20, offset: int = 0, include_external: bool = True,
              db_path: str | None = None) -> dict[str, Any]:
    detail = paper_detail(identifier, db_path=db_path)
    ident = detect_identifier(identifier) or {}
    pmid = str(detail.get("pmid") or "") if detail else ""
    pmcid = str(detail.get("pmcid") or "") if detail else ""
    if not pmid and ident.get("type") == "pmid": pmid = ident["value"]
    if not pmcid and ident.get("type") == "pmcid": pmcid = ident["value"]
    if not pmid and str(identifier).strip().isdigit(): pmid = str(identifier).strip()
    base_id = pmid or pmcid
    source = "MED" if pmid else ("PMC" if pmcid else "")
    status: dict[str, Any] = {"local": "ok" if detail else "not_found"}
    out: dict[str, Any] = {"query_id": identifier, "paper": detail, "status": status,
                           "products": _split(detail.get("products")) if detail else [],
                           "companies": _split(detail.get("companies")) if detail else []}
    if include_external and base_id:
        for kind, hname in (("citations", "europepmc_citations"), ("references", "europepmc_references")):
            try:
                r = _epmc_links(base_id, source, kind, limit, offset)
                out[kind] = r; status[hname] = "ok"
                record_source_health(hname, "ok", total=r.get("total"))
            except Exception as exc:  # noqa: BLE001
                err = f"{type(exc).__name__}: {exc}"
                out[kind] = {"status": "error", "total": None, "results": [], "error": err}
                status[hname] = "error"; record_source_health(hname, "error", error=err)
    else:
        status["europepmc_citations"] = "no_identifier" if not base_id else "skipped"
        status["europepmc_references"] = "no_identifier" if not base_id else "skipped"
    local = _local_links(out["products"], out["companies"])
    out["patents"] = local["patents"]; out["trials"] = local["trials"]
    status["patents"] = local["patents"].get("status"); status["trials"] = local["trials"].get("status")
    out["status"] = status
    out["overall_status"] = "ok" if all(v in ("ok", "not_found", "no_link_term", "no_match", "no_identifier", "skipped") for v in status.values()) else "partial"
    return out


__all__ = ["relations"]
