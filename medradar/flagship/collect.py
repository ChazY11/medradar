"""Evidence collectors for flagship product dossiers (read-only, coverage-aware)."""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .sections import audit_document_sections

DEFAULT_RADAR_DB = os.environ.get("MEDRADAR_RADAR_DB") or "/srv/medradar/data/radar/radar.db"


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _rows(db_path: str, sql: str, params: tuple = ()) -> tuple[list[dict[str, Any]] | None, str | None]:
    if not db_path or not os.path.isfile(db_path):
        return None, "database_not_available"
    try:
        con = sqlite3.connect("file:" + db_path + "?mode=ro", uri=True, timeout=20)
        con.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in con.execute(sql, params).fetchall()], None
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _prefix_bounds(text: str) -> tuple[str, str]:
    last = text[-1]
    return text, text[:-1] + chr(ord(last) + 1)


def query_reference(db_path: str | None, seed: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    ident = seed.get("identity") or {}
    di = str(ident.get("udi_di") or "")
    ref = str(ident.get("ref") or "")
    pma = str(ident.get("pma") or "")
    brand = str(ident.get("brand") or "").split()[0].upper() or ref
    nct = (ident.get("clinical_trials") or [""])[0]
    out: dict[str, Any] = {}
    cov: list[dict[str, Any]] = []
    if not db_path or not os.path.isfile(str(db_path)):
        for src in ("udi_device", "pma_approval", "trial", "fda_document", "maude_failure_index"):
            cov.append({"source": f"reference_slim.{src}", "status": "not_connected", "result_count": 0, "last_updated": None, "error_reason": "reference database not available", "automation_origin": "AUTO_EXISTING"})
        return out, cov
    # UDI rows: target identifiers plus brand-prefix family rows
    lo, hi = _prefix_bounds(brand)
    udi, err = _rows(db_path, "SELECT * FROM udi_device WHERE di = ? OR version_or_model = ? COLLATE NOCASE OR (brand_name >= ? AND brand_name < ?) LIMIT 100", (di, ref, lo, hi))
    out["udi_device"] = udi or []
    target_rows = [r for r in out["udi_device"] if str(r.get("di") or "") == di or str(r.get("version_or_model") or "").upper() == ref.upper()]
    cov.append({"source": "reference_slim.udi_device", "status": "found" if out["udi_device"] else "no_data", "result_count": len(out["udi_device"]), "last_updated": None, "error_reason": err, "automation_origin": "AUTO_EXISTING", "note": f"target_exact_rows={len(target_rows)}; family_rows={len(out['udi_device'])}"})
    if pma:
        rows, err = _rows(db_path, "SELECT * FROM pma_approval WHERE pma_number = ? ORDER BY decision_date LIMIT 200", (pma,))
        out["pma_approval"] = rows or []
        cov.append({"source": "reference_slim.pma_approval", "status": "found" if rows else "no_data", "result_count": len(rows or []), "last_updated": None, "error_reason": err, "automation_origin": "AUTO_EXISTING", "note": f"pma={pma}"})
    else:
        out["pma_approval"] = []
    if nct:
        rows, err = _rows(db_path, "SELECT * FROM trial WHERE nct_id = ? LIMIT 5", (nct,))
        out["trial"] = rows or []
        cov.append({"source": "reference_slim.trial", "status": "found" if rows else "no_data", "result_count": len(rows or []), "last_updated": None, "error_reason": err, "automation_origin": "AUTO_EXISTING", "note": f"nct={nct}"})
    else:
        out["trial"] = []
    if pma:
        docs, err = _rows(db_path, "SELECT document_id,product_id,submission_kind,source_url,sha256,bytes,pages,text_chars,text_state,title,fetched_at,licence_note FROM fda_document WHERE product_id = ? LIMIT 50", (pma,))
        out["fda_document"] = docs or []
        sec_count = 0
        if docs:
            ids = [d["document_id"] for d in docs if d.get("document_id") is not None]
            if ids:
                marks = ",".join("?" for _ in ids)
                got, _ = _rows(db_path, f"SELECT COUNT(*) AS n FROM fda_document_section WHERE document_id IN ({marks})", tuple(ids))
                sec_count = int((got or [{"n": 0}])[0].get("n") or 0)
        sec_rows = []
        if docs:
            ids = [d["document_id"] for d in docs if d.get("document_id") is not None]
            if ids:
                marks = ",".join("?" for _ in ids)
                sec_rows, _ = _rows(db_path, f"SELECT section_id,document_id,section_name,heading_text,char_start,char_end,length(body) AS body_len,body FROM fda_document_section WHERE document_id IN ({marks}) ORDER BY char_start LIMIT 200", tuple(ids))
        out["fda_document_sections"] = {"count": sec_count, "sections": [{"document_id": r.get("document_id"), "section_id": r.get("section_id"), "section_name": r.get("section_name"), "heading_text": r.get("heading_text"), "char_start": r.get("char_start"), "char_end": r.get("char_end"), "body_len": r.get("body_len"), "body": r.get("body")} for r in (sec_rows or [])]}
        cov.append({"source": "reference_slim.fda_document", "status": "found" if docs else "no_data", "result_count": len(docs or []), "last_updated": None, "error_reason": err, "automation_origin": "AUTO_EXISTING", "note": f"pma={pma}; sections={sec_count}"})
    else:
        out["fda_document"] = []; out["fda_document_sections"] = {"count": 0}
    # MAUDE index summary (failure index is partial; zero is not proof of absence)
    m = {}
    for key, sql, params in (
        ("brand_matches", "SELECT COUNT(*) AS n FROM maude_failure_index WHERE brand_norm = ?", (brand,)),
        ("model_matches", "SELECT COUNT(*) AS n FROM maude_failure_index WHERE model_norm = ?", (ref.upper(),)),
        ("product_code_matches", "SELECT COUNT(*) AS n FROM maude_failure_index WHERE product_code = ?", (str(ident.get("product_code") or ""),)),
    ):
        try:
            got, _ = _rows(db_path, sql, params); m[key] = int((got or [{"n": 0}])[0].get("n") or 0)
        except Exception:
            m[key] = None
    # premarket links by exact device_key, 510k search hits, paper-device links
    up, uerr = _rows(db_path, "SELECT * FROM udi_premarket WHERE device_key = ? LIMIT 20", ("di:" + di,)) if di else (None, "no_udi_di")
    out["udi_premarket"] = up or []
    cov.append({"source": "reference_slim.udi_premarket", "status": "found" if up else "no_data", "result_count": len(up or []), "last_updated": None, "error_reason": uerr, "automation_origin": "AUTO_EXISTING"})
    brand_word = brand.split()[0] if brand else ""
    kp, kerr = _rows(db_path, "SELECT k_number,device_name,applicant,product_code,regulation FROM fda_510k_page WHERE upper(coalesce(device_name,'')||' '||coalesce(applicant,'')) LIKE ? LIMIT 20", ("%" + brand_word + "%",)) if brand_word else (None, "no_brand")
    out["fda_510k_page"] = kp or []
    cov.append({"source": "reference_slim.fda_510k_page", "status": "found" if kp else "no_data", "result_count": len(kp or []), "last_updated": None, "error_reason": kerr, "automation_origin": "AUTO_EXISTING", "note": "name/company search hits are candidates, require manual identity verification"})
    pl, perr = _rows(db_path, "SELECT brand,company,paper_id,pmid,title,year,match_level,source FROM paper_device_link WHERE upper(coalesce(brand,'')) LIKE ? LIMIT 50", ("%" + brand_word + "%",)) if brand_word else (None, "no_brand")
    out["paper_device_link"] = pl or []
    cov.append({"source": "reference_slim.paper_device_link", "status": "found" if pl else "no_data", "result_count": len(pl or []), "last_updated": None, "error_reason": perr, "automation_origin": "AUTO_EXISTING"})
    pb, pberr = _rows(db_path, "SELECT paper_brand,udi_brand,match_rule,evidence FROM paper_brand_link WHERE upper(coalesce(udi_brand,'')||' '||coalesce(paper_brand,'')) LIKE ? LIMIT 50", ("%" + brand_word + "%",)) if brand_word else (None, "no_brand")
    out["paper_brand_link"] = pb or []
    cov.append({"source": "reference_slim.paper_brand_link", "status": "found" if pb else "no_data", "result_count": len(pb or []), "last_updated": None, "error_reason": pberr, "automation_origin": "AUTO_EXISTING"})
    company_token = str(ident.get("company") or ident.get("manufacturer") or "").split(",")[0].split()[0] if (ident.get("company") or ident.get("manufacturer")) else ""
    pr, prerr = _rows(db_path, "SELECT a.patent_id,a.organization,a.assignee_type,b.title,b.patent_date,b.patent_type FROM bulk_patent_assignee a LEFT JOIN bulk_patent b ON b.patent_id=a.patent_id WHERE upper(coalesce(a.organization,'')) LIKE ? LIMIT 50", ("%" + company_token.upper() + "%",)) if company_token else (None, "no_company")
    out["bulk_patent_assignee"] = pr or []
    cov.append({"source": "reference_slim.bulk_patent_assignee", "status": "found" if pr else "no_data", "result_count": len(pr or []), "last_updated": None, "error_reason": prerr, "automation_origin": "AUTO_EXISTING", "note": "company/assignee-level index hits; not product-application confirmation"})
    out["maude_failure_index"] = m
    cov.append({"source": "reference_slim.maude_failure_index", "status": "found" if any((v or 0) > 0 for v in m.values()) else "no_data", "result_count": sum(v or 0 for v in m.values() if isinstance(v, int)), "last_updated": None, "error_reason": None, "automation_origin": "AUTO_EXISTING", "note": "failure index covers selected product codes/dates; 0 is not proof of absence"})
    return out, cov


def query_radar(db_path: str | None, seed: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    ident = seed.get("identity") or {}
    brand = str(ident.get("brand") or "").split()[0] or str(ident.get("ref") or "")
    pma = str(ident.get("pma") or "")
    out: dict[str, Any] = {"radar_events": [], "radar_reports": {}}
    cov: list[dict[str, Any]] = []
    if not db_path or not os.path.isfile(str(db_path)):
        cov.append({"source": "radar.db.intel_event", "status": "not_connected", "result_count": 0, "last_updated": None, "error_reason": "radar database not available", "automation_origin": "AUTO_EXISTING"})
        cov.append({"source": "radar.db.research_report", "status": "not_connected", "result_count": 0, "last_updated": None, "error_reason": "radar database not available", "automation_origin": "AUTO_EXISTING"})
        return out, cov
    like = "%" + brand + "%"
    events, err = _rows(db_path, "SELECT event_id,event_type,title,source_id,event_date,first_detected_at FROM intel_event WHERE title LIKE ? OR title LIKE ? ORDER BY first_detected_at DESC LIMIT 50", (like, "%" + pma + "%"))
    out["radar_events"] = events or []
    cov.append({"source": "radar.db.intel_event", "status": "found" if events else "no_data", "result_count": len(events or []), "last_updated": (events or [{}])[0].get("first_detected_at") if events else None, "error_reason": err, "automation_origin": "AUTO_EXISTING"})
    reports: dict[str, Any] = {}
    rerr = None
    if pma:
        n, rerr = _rows(db_path, "SELECT COUNT(*) AS n FROM research_report WHERE subject = ?", (pma,))
        reports["pma_subject_count"] = int((n or [{"n": 0}])[0].get("n") or 0)
        kinds, _ = _rows(db_path, "SELECT kind, COUNT(*) AS n FROM research_report WHERE subject = ? GROUP BY kind", (pma,))
        reports["pma_subject_kinds"] = kinds or []
    out["radar_reports"] = reports
    rc = sum(int(k.get("n") or 0) for k in reports.get("pma_subject_kinds") or [])
    cov.append({"source": "radar.db.research_report", "status": "found" if rc else "no_data", "result_count": rc, "last_updated": None, "error_reason": rerr, "automation_origin": "AUTO_EXISTING"})
    return out, cov


def collect_evidence(seed: dict[str, Any], *, reference_db: str | None = None, radar_db: str | None = None,
                     reference_snapshot: str | None = None, dossier: str | None = None, pdf_audit: str | None = None) -> dict[str, Any]:
    ident = seed.get("identity") or {}
    coverage: list[dict[str, Any]] = []
    reference: dict[str, Any] = {}
    radar: dict[str, Any] = {}
    if reference_snapshot and os.path.isfile(reference_snapshot):
        snap = json.loads(Path(reference_snapshot).read_text(encoding="utf-8"))
        reference = {k: snap.get(k, {}) for k in ("udi_device", "pma_approval", "trial", "fda_document", "fda_document_sections", "maude_failure_index", "radar_events", "radar_reports", "udi_premarket", "fda_510k_page", "paper_device_link", "paper_brand_link", "bulk_patent_assignee") if k in snap}
        queried_at = (snap.get("metadata") or {}).get("queried_at")
        udi = reference.get("udi_device") or []; pma_rows = reference.get("pma_approval") or []
        trials = reference.get("trial") or []; docs = reference.get("fda_document") or []
        secs = reference.get("fda_document_sections") or {}; maude = reference.get("maude_failure_index") or {}
        coverage.extend([
            {"source": "reference_slim.udi_device", "status": "found" if udi else "no_data", "result_count": len(udi), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING", "note": f"snapshot: {reference_snapshot}"},
            {"source": "reference_slim.pma_approval", "status": "found" if pma_rows else "no_data", "result_count": len(pma_rows), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING"},
            {"source": "reference_slim.trial", "status": "found" if trials else "no_data", "result_count": len(trials), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING"},
            {"source": "reference_slim.fda_document", "status": "found" if docs else "no_data", "result_count": len(docs), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING", "note": f"sections={int(secs.get('count') or 0)}"},
            {"source": "reference_slim.fda_document_section", "status": "found" if int(secs.get('count') or 0) else "no_data", "result_count": int(secs.get('count') or 0), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING", "note": "section metadata; pollution quarantined (see data_quality)"},
            {"source": "reference_slim.maude_failure_index", "status": "found" if any((v or 0) > 0 for v in maude.values() if isinstance(v, int)) else "no_data", "result_count": sum(v or 0 for v in maude.values() if isinstance(v, int)), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING", "note": "index lookup only; zero is not proof of absence"},
            {"source": "reference_slim.udi_premarket", "status": "found" if reference.get("udi_premarket") else "no_data", "result_count": len(reference.get("udi_premarket") or []), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING"},
            {"source": "reference_slim.fda_510k_page", "status": "found" if reference.get("fda_510k_page") else "no_data", "result_count": len(reference.get("fda_510k_page") or []), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING", "note": "name/company search hits; verify identity manually"},
            {"source": "reference_slim.paper_device_link", "status": "found" if reference.get("paper_device_link") else "no_data", "result_count": len(reference.get("paper_device_link") or []), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING"},
            {"source": "reference_slim.paper_brand_link", "status": "found" if reference.get("paper_brand_link") else "no_data", "result_count": len(reference.get("paper_brand_link") or []), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING"},
        ])
        # snapshot may include radar data too; fill radar
        if "radar_events" in snap or "radar_reports" in snap:
            radar = {"radar_events": snap.get("radar_events") or [], "radar_reports": snap.get("radar_reports") or {}}
            coverage.append({"source": "radar.db.intel_event", "status": "found" if radar["radar_events"] else "no_data", "result_count": len(radar["radar_events"]), "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING"})
            rep_count = int((radar["radar_reports"] or {}).get("P230030_count") or (radar["radar_reports"] or {}).get("pma_subject_count") or 0) if isinstance(radar["radar_reports"], dict) else 0
            coverage.append({"source": "radar.db.research_report", "status": "found" if rep_count else "no_data", "result_count": rep_count, "last_updated": queried_at, "error_reason": None, "automation_origin": "AUTO_EXISTING"})
    elif reference_db:
        reference, cov = query_reference(reference_db, seed)
        coverage.extend(cov)
    else:
        coverage.append({"source": "reference_slim.db", "status": "not_connected", "result_count": 0, "last_updated": None, "error_reason": "no reference_db or snapshot supplied", "automation_origin": "AUTO_EXISTING"})
    if not radar and radar_db:
        radar, cov = query_radar(radar_db, seed)
        coverage.extend(cov)
    elif not radar and not reference_snapshot:
        coverage.append({"source": "radar.db", "status": "not_connected", "result_count": 0, "last_updated": None, "error_reason": "no radar_db or snapshot supplied", "automation_origin": "AUTO_EXISTING"})
    dossier_data = None
    if dossier and os.path.isfile(dossier):
        try:
            dossier_data = json.loads(Path(dossier).read_text(encoding="utf-8"))
            coverage.append({"source": "existing_dossier", "status": "found", "result_count": len(dossier_data.get("sources") or []), "last_updated": dossier_data.get("generated_at"), "error_reason": None, "automation_origin": "AGENT_RESEARCH", "note": dossier})
        except ValueError as exc:
            coverage.append({"source": "existing_dossier", "status": "failed", "result_count": 0, "last_updated": None, "error_reason": f"invalid JSON: {exc}", "automation_origin": "AGENT_RESEARCH"})
    elif dossier:
        coverage.append({"source": "existing_dossier", "status": "no_data", "result_count": 0, "last_updated": None, "error_reason": "dossier path not found", "automation_origin": "AGENT_RESEARCH"})
    pdf_data = None
    if pdf_audit and os.path.isfile(pdf_audit):
        try:
            pdf_data = json.loads(Path(pdf_audit).read_text(encoding="utf-8"))
            docs = pdf_data.get("documents") or []
            coverage.append({"source": "fda_pdf_page_audit", "status": "found", "result_count": len(docs), "last_updated": pdf_data.get("generated_at"), "error_reason": None, "automation_origin": "AUTO_NEW", "note": f"documents={[(d.get('document') or {}).get('doc_id') for d in docs]}"})
        except ValueError as exc:
            coverage.append({"source": "fda_pdf_page_audit", "status": "failed", "result_count": 0, "last_updated": None, "error_reason": f"invalid JSON: {exc}", "automation_origin": "AUTO_NEW"})
    elif pdf_audit:
        coverage.append({"source": "fda_pdf_page_audit", "status": "no_data", "result_count": 0, "last_updated": None, "error_reason": "pdf audit path not found", "automation_origin": "AUTO_NEW"})
    return {"collected_at": utc_now(), "reference": reference, "radar": radar, "dossier": dossier_data, "pdf_audit": pdf_data,
            "coverage": coverage, "inputs": {"reference_db": reference_db, "radar_db": radar_db,
            "reference_snapshot": reference_snapshot, "dossier": dossier, "pdf_audit": pdf_audit}}


def build_snapshot(seed: dict[str, Any], reference_db: str, radar_db: str | None = None) -> dict[str, Any]:
    """Build a reproducible, body-free snapshot from read-only reference/radar DBs."""
    reference, cov_ref = query_reference(reference_db, seed)
    radar: dict[str, Any] = {"radar_events": [], "radar_reports": {}}
    if radar_db:
        radar, _ = query_radar(radar_db, seed)
    # sanitize sections: keep audit metadata only (no full text) and never commit bodies
    audit = audit_document_sections(reference)
    docs = reference.get("fda_document") or []
    document = {"document_id": docs[0].get("document_id"), "product_id": docs[0].get("product_id"), "title": docs[0].get("title"),
                "pages": docs[0].get("pages"), "text_chars": docs[0].get("text_chars")} if docs else {}
    reference["fda_document_sections"] = {"count": audit.get("section_count", 0), "document": document,
                                          "sections": audit.get("sections") or [], "queried_at": utc_now()}
    reference["radar_events"] = radar.get("radar_events") or []
    reference["radar_reports"] = radar.get("radar_reports") or {}
    reference["metadata"] = {"queried_at": utc_now(), "reference_db": reference_db, "radar_db": radar_db, "queries": "read-only", "coverage": cov_ref}
    return reference


__all__ = ["collect_evidence", "query_reference", "query_radar", "build_snapshot", "utc_now"]
