"""Config-driven candidate identity scanning (no product names hardcoded in algorithm)."""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any

from .identity import ROOT as REPO_ROOT


def default_candidates_path() -> Path:
    return REPO_ROOT / "config" / "flagship" / "candidates.json"


def load_candidates(path: str | os.PathLike[str] | None = None) -> dict[str, Any]:
    p = Path(path) if path else default_candidates_path()
    return json.loads(p.read_text(encoding="utf-8"))


def _rows(con: sqlite3.Connection, sql: str, params: tuple = ()) -> list[dict[str, Any]]:
    try:
        return [dict(r) for r in con.execute(sql, params).fetchall()]
    except Exception:
        return []


def _udi_select(con: sqlite3.Connection, table: str, match: str, companies: list[str]) -> list[dict[str, Any]]:
    if table not in ("udi_brand_fts", "udi_model_fts"):
        return []
    base = f"select d.device_key,d.di,d.brand_name,d.company_name,d.version_or_model,d.catalog_number,d.product_codes from {table} f join udi_device d on d.rowid=f.rowid where {table} match ?"
    params: list[Any] = [match]
    if companies:
        clauses = " or ".join("lower(coalesce(d.company_name,'')) like ?" for _ in companies)
        base += " and (" + clauses + ")"; params.extend(companies)
    base += " limit 60"
    return _rows(con, base, tuple(params))


def _dedupe(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set(); out = []
    for r in rows:
        key = str(r.get("di") or r.get("device_key") or "")
        if key and key not in seen:
            seen.add(key); out.append(r)
    return out


def scan_candidates(reference_db: str, config_or_path: dict[str, Any] | str | os.PathLike[str] | None = None, limit: int = 30) -> dict[str, Any]:
    cfg = config_or_path if isinstance(config_or_path, dict) else load_candidates(config_or_path)
    if not reference_db or not os.path.isfile(reference_db):
        return {"schema": "flagship-001.candidate-scan.v1", "source": reference_db, "error": "reference_db_not_available", "candidates": []}
    con = sqlite3.connect("file:" + str(reference_db) + "?mode=ro", uri=True, timeout=20)
    con.row_factory = sqlite3.Row
    results = []
    try:
        for c in cfg.get("candidates") or []:
            q = c.get("queries") or {}
            companies = [str(x).lower() for x in (q.get("company_patterns") or [])]
            udi_rows: list[dict[str, Any]] = []
            for m in q.get("brand_fts") or []:
                udi_rows.extend(_udi_select(con, "udi_brand_fts", str(m), companies))
            for m in q.get("model_fts") or []:
                # model queries are not company-filtered in the same way; filter client-side when companies exist
                got = _udi_select(con, "udi_model_fts", str(m), [])
                if companies:
                    got = [r for r in got if any(pat.strip("%") in str(r.get("company_name") or "").lower() for pat in companies)]
                udi_rows.extend(got)
            udi_rows = _dedupe(udi_rows)[:limit]
            terms = [str(t) for t in (q.get("terms") or []) if t]
            pma_rows = []; k_rows = []; trial_rows = []
            for term in terms[:3]:
                pat = "%" + term.upper() + "%"
                pma_rows.extend(_rows(con, "select pma_number,supplement_number,applicant,trade_name,decision_date,decision_code,product_code from pma_approval where upper(coalesce(trade_name,'')||' '||coalesce(generic_name,'')||' '||coalesce(applicant,'')) like ? order by decision_date desc limit 8", (pat,)))
                k_rows.extend(_rows(con, "select k_number,device_name,applicant,product_code,regulation from fda_510k_page where upper(coalesce(device_name,'')||' '||coalesce(applicant,'')) like ? limit 8", (pat,)))
                trial_rows.extend(_rows(con, "select nct_id,title,lead_sponsor,status from trial where upper(coalesce(title,'')||' '||coalesce(interventions,'')) like ? limit 5", (pat,)))
            results.append({"number": c.get("number"), "slug": c.get("slug"), "name": c.get("name"), "status_configured": c.get("status"),
                            "target_ready_for_seed_configured": c.get("target_ready_for_seed"), "anchors": c.get("anchors") or {},
                            "udi_rows": udi_rows, "pma_samples": pma_rows[:12], "k510_samples": k_rows[:12], "trial_samples": trial_rows[:10],
                            "gaps": c.get("gaps") or []})
    finally:
        con.close()
    return {"schema": "flagship-001.candidate-scan.v1", "source": str(reference_db), "generated_at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"), "candidates": results}


def discover(query: str, reference_db: str, limit: int = 30) -> dict[str, Any]:
    """Discover candidate UDI rows for an unconfigured product from a name/model query using FTS."""
    q = " ".join(str(query or "").split())
    tokens = [t for t in __import__("re").findall(r"[A-Za-z0-9-]{3,}", q) if t.lower() not in ("the", "and", "for", "with")]
    out: dict[str, Any] = {"schema": "flagship-001.discover.v1", "query": q, "status": "not_found", "requires_disambiguation": False, "candidates": [], "reference_db": reference_db if reference_db and os.path.isfile(str(reference_db)) else None, "reason": ""}
    if not q:
        out.update({"status": "incomplete", "reason": "empty query"}); return out
    if not out["reference_db"]:
        out["reference_db"] = None; out["reason"] = "reference_db_not_available"; return out
    con = sqlite3.connect("file:" + str(reference_db) + "?mode=ro", uri=True, timeout=20); con.row_factory = sqlite3.Row
    rows_by_di: dict[str, dict[str, Any]] = {}
    try:
        for tok in tokens[:6]:
            for table in ("udi_brand_fts", "udi_model_fts"):
                try:
                    rows = _rows(con, f"select d.device_key,d.di,d.brand_name,d.company_name,d.version_or_model,d.catalog_number,d.product_codes from {table} f join udi_device d on d.rowid=f.rowid where {table} match ? limit 40", ('"' + tok.replace('"', '""') + '"',))
                except Exception:
                    rows = []
                for r in rows:
                    key = str(r.get("di") or r.get("device_key") or "")
                    if key: rows_by_di.setdefault(key, r)
    finally:
        con.close()
    toks_l = [t.lower() for t in tokens]
    scored = []
    for r in rows_by_di.values():
        blob = " ".join(str(r.get(k) or "") for k in ("brand_name", "company_name", "version_or_model", "catalog_number", "product_codes")).lower()
        score = sum(1 for t in toks_l if t in blob)
        if score > 0:
            scored.append((score, r))
    scored.sort(key=lambda x: (-x[0], str(x[1].get("brand_name") or ""), str(x[1].get("version_or_model") or "")))
    candidates = []
    for score, r in scored[:limit]:
        candidates.append({"di": r.get("di"), "device_key": r.get("device_key"), "brand_name": r.get("brand_name"), "company_name": r.get("company_name"),
                           "version_or_model": r.get("version_or_model"), "catalog_number": r.get("catalog_number"), "product_codes": r.get("product_codes"),
                           "match_method": "fts_brand_model_token", "token_hits": score})
    out["candidates"] = candidates
    if not candidates:
        out["status"] = "not_found"; out["reason"] = "no UDI FTS match"
    elif len(candidates) == 1:
        out["status"] = "candidate"; out["reason"] = "single UDI row candidate; verify identity before selecting"
    else:
        out["status"] = "ambiguous"; out["requires_disambiguation"] = True; out["reason"] = f"{len(candidates)} UDI candidates; never auto-select"
    return out


__all__ = ["scan_candidates", "discover", "load_candidates", "default_candidates_path"]
