"""Unified flagship evidence reader for MedRadar device pages and APIs.

Self-contained, read-only service over docs/data/flagship/*.json. It never writes data,
never fabricates facts, and keeps provenance fields on every evidence item:
source_id, source_url, page_or_section, subject_id, match_method, evidence_grade,
verification_status, scope, observed_at.
"""
from __future__ import annotations

import hashlib
import html
import json
import os
import re
import threading
from pathlib import Path
from urllib.parse import quote
from typing import Any, Iterable

SCHEMA = "medradar.flagship.evidence.v1"
SCHEMA_RESOLUTION = "medradar.flagship.resolution.v1"
_CACHE: dict[str, tuple[float, Any]] = {}
_LOCK = threading.Lock()
_SKIP_FILES = {"PORTFOLIO.json", "SCHEMA-AUDIT.json"}
_SKIP_PREFIXES = ("candidates-", "bench", "check", "index")
_SKIP_SUFFIXES = (".research-package-v1.json", ".media-index.json", ".contract-v1.json", ".ui.json", ".evidence.json", ".fda-pages.json")
_SOURCE_ID_RE = re.compile(r"\b[A-Z]\d{2}\b")
DEFAULT_ALIASES: dict[str, Any] = {
    "FARAWAVE-01": {
        "queries": ["FARAWAVE", "FARAWAVE 31mm", "FARAWAVE 31 mm", "FARAWAVE 1.0", "FARAWAVE 1.0 31mm",
                    "Boston Scientific FARAWAVE", "Boston Scientific FARAWAVE 31 mm",
                    "波士顿科学 脉冲电场消融导管", "波士顿科学 FARAWAVE", "脉冲电场消融导管 31mm"],
        "negative_terms": ["NAV", "FARAWAVE NAV", "35mm", "35 mm", "FARASTAR", "FARADRIVE"],
        "target_variant_note": "目标为 FARAWAVE 1.0 31 mm（REF M004PF41M401 / UDI-DI 00191506043148）；FARAWAVE NAV、35 mm、FARASTAR、FARADRIVE 属独立变体/配套设备，不合并为同一产品。",
    }
}


_ID_KEYS = ("udi_di", "primary_di", "primary_id", "di", "ref", "model", "catalog_number", "pma", "pma_number", "product_code")


def _first_existing(paths: Iterable[Path]) -> Path | None:
    for p in paths:
        try:
            if p.is_dir():
                return p
        except OSError:
            continue
    return None


def data_dir(explicit: str | Path | None = None) -> Path | None:
    here = Path(__file__).resolve()
    root = here.parents[2] if len(here.parents) > 2 else Path.cwd()
    candidates: list[Path] = []
    if explicit:
        candidates.append(Path(explicit))
    env = os.environ.get("MEDRADAR_FLAGSHIP_DIR")
    if env:
        candidates.append(Path(env))
    candidates += [root / "docs" / "data" / "flagship", Path("/srv/medradar/radar/app/docs/data/flagship"),
                   Path.cwd() / "docs" / "data" / "flagship"]
    return _first_existing(candidates)


def aliases_path(explicit: str | Path | None = None) -> Path | None:
    here = Path(__file__).resolve()
    root = here.parents[2] if len(here.parents) > 2 else Path.cwd()
    cands = ([Path(explicit)] if explicit else []) + [root / "config" / "flagship" / "aliases.json",
                                                       Path("/srv/medradar/radar/app/config/flagship/aliases.json"),
                                                       Path.cwd() / "config" / "flagship" / "aliases.json"]
    return next((p for p in cands if p.is_file()), None)


def _load_json(path: Path) -> Any:
    try:
        st = path.stat(); key = str(path)
        with _LOCK:
            hit = _CACHE.get(key)
            if hit and hit[0] == st.st_mtime:
                return hit[1]
        with path.open("r", encoding="utf-8") as fh:
            value = json.load(fh)
        with _LOCK:
            _CACHE[key] = (st.st_mtime, value)
        return value
    except (OSError, ValueError):
        return None


def _norm(value: Any) -> str:
    text = str(value or "").casefold().strip()
    return re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", text)


def _clean_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def load_aliases(explicit: str | Path | None = None) -> dict[str, Any]:
    p = aliases_path(explicit)
    data = _load_json(p) if p else {}
    cfg = {k: dict(v) for k, v in DEFAULT_ALIASES.items()}
    if isinstance(data, dict):
        file_cfg = data.get("aliases") if isinstance(data.get("aliases"), dict) else data
        for slug, val in file_cfg.items():
            if not isinstance(val, dict): continue
            base = cfg.setdefault(slug, {})
            for k, v in val.items():
                if isinstance(v, list) and isinstance(base.get(k), list):
                    base[k] = list(dict.fromkeys(base[k] + v))
                else:
                    base[k] = v
    return {"schema": "flagship-001.aliases.v1", "aliases": cfg}


def _identity_of(raw: dict[str, Any]) -> dict[str, Any]:
    ident = raw.get("identity") if isinstance(raw.get("identity"), dict) else {}
    out: dict[str, Any] = {}
    for k in ("manufacturer", "regulatory_applicant", "brand", "product_family", "specific_model", "model",
              "ref", "REF", "udi_di", "primary_di", "primary_id", "pma", "product_code", "recall", "clinical_trial"):
        if ident.get(k) not in (None, "", [], {}):
            out[k] = ident[k]
    # normalise common aliases across the ten JSON shapes
    if not out.get("udi_di"):
        u = raw.get("udi") if isinstance(raw.get("udi"), dict) else {}
        out["udi_di"] = u.get("primary_di") or u.get("di") or out.get("primary_di") or out.get("primary_id")
    if not out.get("ref"):
        out["ref"] = out.get("model") or out.get("REF")
    if not out.get("pma"):
        reg = raw.get("regulatory") if isinstance(raw.get("regulatory"), dict) else {}
        out["pma"] = reg.get("pma") or out.get("pma_number")
    if not out.get("product_code"):
        reg = raw.get("regulatory") if isinstance(raw.get("regulatory"), dict) else {}
        out["product_code"] = reg.get("product_code")
    # 510(k) anchors (K-number) may sit under regulatory / regulatory_anchor / k_numbers
    kn: set[str] = set()
    try:
        found = re.findall(r"\bK\d{6}\b", json.dumps({k: raw.get(k) for k in ("identity", "regulatory", "regulatory_anchor", "k_numbers")}, ensure_ascii=False, default=str).upper())
        kn.update(found)
    except Exception:
        pass
    if kn:
        out["k_numbers"] = sorted(kn)
    return {k: v for k, v in out.items() if v not in (None, "", [], {})}


def _source_list(raw: dict[str, Any]) -> list[dict[str, Any]]:
    out = []
    for s in raw.get("sources") or []:
        if not isinstance(s, dict): continue
        out.append({"id": s.get("id"), "title": s.get("title"), "url": s.get("url"), "publisher": s.get("publisher"),
                    "source_type": s.get("type") or s.get("source_type"), "evidence_grade": s.get("evidence_grade") or s.get("grade"),
                    "note": s.get("note"), "origin": s.get("origin")})
    return out


def _aliases_for(slug: str, raw: dict[str, Any], env: dict[str, Any]) -> dict[str, Any]:
    cfg = (env.get("aliases") or env).get(slug) if isinstance(env, dict) else {}
    if not isinstance(cfg, dict): cfg = {}
    values: list[str] = []
    for k in ("title_zh", "title_en"):
        if raw.get(k): values.append(str(raw.get(k)))
    ident = _identity_of(raw)
    for k in ("brand", "product_family", "specific_model", "manufacturer"):
        if ident.get(k): values.append(str(ident[k]))
    values += [str(x) for x in (cfg.get("queries") or [])]
    seen: set[str] = set(); uniq = []
    for v in values:
        nk = _norm(v)
        if nk and nk not in seen:
            seen.add(nk); uniq.append(v)
    return {"queries": uniq, "negative_terms": list(cfg.get("negative_terms") or []),
            "target_variant_note": cfg.get("target_variant_note") or "", "negative_terms_norm": [_norm(x) for x in (cfg.get("negative_terms") or []) if _norm(x)]}


def _load_products(explicit_dir: str | Path | None = None, explicit_aliases: str | Path | None = None) -> list[dict[str, Any]]:
    d = data_dir(explicit_dir)
    if not d: return []
    env = load_aliases(explicit_aliases)
    products = []
    for path in sorted(d.glob("*.json")):
        if path.name in _SKIP_FILES or path.name.startswith(_SKIP_PREFIXES) or path.name.endswith(_SKIP_SUFFIXES): continue
        raw = _load_json(path)
        if not isinstance(raw, dict) or not isinstance(raw.get("identity"), dict): continue
        if str(raw.get("schema_version") or "").startswith("flagship-001.portfolio"): continue
        ident = _identity_of(raw)
        if not any(ident.get(k) for k in _ID_KEYS) and not ident.get("brand"): continue
        slug = path.stem
        products.append({"slug": slug, "path": str(path), "raw": raw, "identity": ident,
                         "product_id": raw.get("product_id") or slug,
                         "title_zh": raw.get("title_zh") or raw.get("title_en") or slug,
                         "title_en": raw.get("title_en") or raw.get("title_zh") or slug,
                         "aliases": _aliases_for(slug, raw, env)})
    return products


def list_products(explicit_dir: str | Path | None = None) -> list[dict[str, Any]]:
    out = []
    dd = data_dir(explicit_dir)
    for p in _load_products(explicit_dir):
        raw = p["raw"]; slug = p["slug"]; base = Path(p["path"]).parent
        rp_file = base / f"{slug}.research-package-v1.json"; mi_file = base / f"{slug}.media-index.json"
        rp = _load_json(rp_file) if rp_file.is_file() else None
        mi = _load_json(mi_file) if mi_file.is_file() else None
        mi_assets = len(mi.get("assets") or []) if isinstance(mi, dict) and isinstance(mi.get("assets"), list) else 0
        out.append({"slug": slug, "product_id": p["product_id"], "title_zh": p["title_zh"], "title_en": p["title_en"],
                    "identity": {k: p["identity"].get(k) for k in ("manufacturer", "brand", "product_family", "specific_model", "ref", "udi_di", "pma", "product_code") if p["identity"].get(k)},
                    "research_updated_at": raw.get("generated_at"), "sources": len(raw.get("sources") or []),
                    "specs_count": len(raw.get("specifications") or []),
                    "has_research_package": isinstance(rp, dict), "has_media_index": isinstance(mi, dict), "media_assets": mi_assets,
                    "research_package": {"fda_documents": len((rp or {}).get("fda_documents") or []),
                                         "engineering_verification": len((rp or {}).get("engineering_verification") or []),
                                         "rd_questions": len((rp or {}).get("rd_questions") or [])} if isinstance(rp, dict) else None})
    return out


def _ref_values(refs: Any) -> set[str]:
    vals: set[str] = set()
    for r in refs or []:
        if isinstance(r, dict):
            for k in ("di", "version_or_model", "catalog_number", "device_key"):
                v = r.get(k)
                if v: vals.add(_norm(str(v).replace("di:", "")))
        else:
            for k in ("di", "version_or_model", "catalog_number", "device_key"):
                v = getattr(r, k, None)
                if v: vals.add(_norm(str(v).replace("di:", "")))
    return {v for v in vals if v}


def _product_candidate_row(p: dict[str, Any]) -> dict[str, Any]:
    ident = p["identity"]
    return {"slug": p["slug"], "product_id": p["product_id"], "title_zh": p["title_zh"], "title_en": p["title_en"],
            "manufacturer": ident.get("manufacturer"), "brand": ident.get("brand"), "ref": ident.get("ref"),
            "udi_di": ident.get("udi_di"), "pma": ident.get("pma"), "model": ident.get("specific_model") or ident.get("model")}


def resolve_flagship(query: str, refs: Any = None, *, explicit_dir: str | Path | None = None,
                     explicit_aliases: str | Path | None = None) -> dict[str, Any]:
    raw_q = _clean_text(query)
    qn = _norm(raw_q)
    base: dict[str, Any] = {"schema": SCHEMA_RESOLUTION, "query": raw_q, "status": "not_found", "matched_by": None,
                            "confidence": 0, "candidates": [], "excluded": [], "note": ""}
    if not qn:
        return base
    products = _load_products(explicit_dir, explicit_aliases)
    scored: list[tuple[int, dict[str, Any], str]] = []
    excluded: list[dict[str, Any]] = []
    ref_vals = _ref_values(refs)
    for p in products:
        ident = p["identity"]; al = p["aliases"]
        neg_hit = next((t for t in al["negative_terms_norm"] if t and t in qn), None)
        # page refs can still identify a product if the query itself carries no excluded variant term
        id_hits = []
        for k in ("udi_di", "primary_di", "primary_id", "di"):
            if ident.get(k) and _norm(ident[k]) == qn: id_hits.append(("udi_di", 100))
        for k in ("ref", "model", "catalog_number"):
            if ident.get(k) and _norm(ident[k]) == qn: id_hits.append(("ref", 95))
        if ident.get("pma") and _norm(ident["pma"]) == qn: id_hits.append(("pma_system_anchor", 70))
        if any(_norm(k) == qn for k in (ident.get("k_numbers") or [])): id_hits.append(("k510_anchor", 75))
        if ident.get("product_code") and _norm(ident["product_code"]) == qn and k == "udi_di" and False: pass
        if ref_vals:
            id_vals = {_norm(ident.get(k)) for k in ("udi_di", "ref", "model", "catalog_number", "primary_di", "primary_id") if ident.get(k)}
            if id_vals & ref_vals: id_hits.append(("device_page_ref", 98))
        alias_hit = None
        if any(_norm(a) == qn for a in al["queries"]): alias_hit = ("alias_exact", 85)
        elif qn in {_norm(x) for x in al["queries"]} or (len(qn) >= 4 and any(qn in _norm(a) or _norm(a) in qn for a in al["queries"] if len(_norm(a)) >= 4)):
            alias_hit = ("alias_partial", 55)
        best = max(id_hits, key=lambda x: x[1]) if id_hits else (alias_hit or None)
        if not best:
            continue
        method, score = best
        if neg_hit:
            # explicit variant/accessory term (e.g. NAV, 35mm): never silently map to this target product
            if method != "udi_di" and method != "ref":
                excluded.append({**_product_candidate_row(p), "reason": f"query contains excluded target variant/accessory term: {neg_hit}"})
                continue
        scored.append((score, p, method))
    if not scored:
        if excluded:
            base.update({"status": "variant_excluded", "excluded": excluded,
                         "note": "查询命中同族/配套词的排除项，不能自动归入目标型号；请使用精确 REF/UDI 或选择候选。",
                         "candidates": [{"slug": x["slug"], **{k: x.get(k) for k in ("ref", "udi_di")}} for x in excluded]})
        return base
    scored.sort(key=lambda x: (-x[0], -int(bool(x[2] == "udi_di")), x[1]["slug"]))
    top = scored[0][0]
    winners = [x for x in scored if x[0] == top]
    if len(winners) > 1:
        # if exact id/alias still matches multiple products, never pick silently
        base.update({"status": "ambiguous", "candidates": [_product_candidate_row(p) for _, p, _ in scored],
                     "note": "多个产品命中同一查询，请使用精确 REF/UDI 或选择候选。"})
        return base
    score, p, method = winners[0]
    res = _payload_for_product(p, raw_q, method, score)
    res["excluded"] = excluded
    return res


def _src_ids(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)): raw = " ".join(str(x) for x in value)
    else: raw = str(value or "")
    return sorted(set(_SOURCE_ID_RE.findall(raw)))


def _grade_code(value: Any) -> str:
    m = re.match(r"\s*([A-E])", str(value or "").strip().upper())
    return m.group(0) if m else str(value or "C")


def _verification(grade: Any, status: Any = "") -> str:
    g = str(grade or "").strip().upper(); s = str(status or "").casefold()
    if "conflict" in s: return "conflict"
    if "candidate" in s or "hypothesis" in s or g.startswith("E"): return "candidate"
    if "unknown" in s or not g: return "unknown"
    if g.startswith("A"): return "confirmed" if ("fact" in s or not s or "confirmed" in s or "verified" in s) else "supported"
    return "supported"


def _portfolio_conflicts(slug: str, raw: dict[str, Any], product_path: str) -> list[dict[str, Any]]:
    """Compare the portfolio combination index with the dossier (source priority: dossier wins)."""
    ppath = Path(product_path).parent / "PORTFOLIO.json"
    if not ppath.is_file(): return []
    pf = _load_json(ppath)
    if not isinstance(pf, dict): return []
    row = next((r for r in (pf.get("rows") or []) if isinstance(r, dict) and r.get("file") == slug), None)
    if not row: return []
    out: list[dict[str, Any]] = []
    ident = _identity_of(raw)
    pm = raw.get("postmarket_maude") if isinstance(raw.get("postmarket_maude"), dict) else {}
    if pm:
        summary_parts = []
        if pm.get("total_at_query") is not None: summary_parts.append(f"broad={pm.get('total_at_query')}")
        m31 = pm.get("maude_31mm_analysis") if isinstance(pm.get("maude_31mm_analysis"), dict) else {}
        if m31.get("total") is not None: summary_parts.append(f"31mm={m31.get('total')}")
        udi21 = m31.get("udi21_analysis") if isinstance(m31.get("udi21_analysis"), dict) else {}
        if udi21.get("n") is not None: summary_parts.append(f"udi_exact={udi21.get('n')}")
        pmaude = str(row.get("maude") or "")
        if (not pmaude or "not extracted" in pmaude.casefold() or pmaude.strip() in ("", "—")) and summary_parts:
            out.append({"topic": "maude", "portfolio_value": pmaude or None, "dossier_value": "; ".join(summary_parts),
                        "resolution": "use dossier postmarket_maude scoped counts; do not use portfolio placeholder",
                        "authoritative_source_file": Path(product_path).name})
        elif pmaude and summary_parts and ("not extracted" not in pmaude.casefold()):
            # keep both for transparency when both are populated (portfolio is summary, dossier is authoritative)
            out.append({"topic": "maude_summary_present", "portfolio_value": pmaude, "dossier_value": "; ".join(summary_parts),
                        "resolution": "dossier scoped counts remain authoritative; portfolio is a derived summary",
                        "authoritative_source_file": Path(product_path).name})
    src_raw = raw.get("sources") if isinstance(raw.get("sources"), list) else []
    try:
        if row.get("sources") is not None and int(row.get("sources")) != len(src_raw):
            out.append({"topic": "source_count", "portfolio_value": row.get("sources"), "dossier_value": len(src_raw),
                        "resolution": "use dossier sources list; portfolio count is derived", "authoritative_source_file": Path(product_path).name})
    except (TypeError, ValueError):
        pass
    recalls = raw.get("recalls") if isinstance(raw.get("recalls"), list) else []
    rnums = [str(r.get("number")) for r in recalls if isinstance(r, dict) and r.get("number")]
    if rnums and str(row.get("recall") or "").strip() and str(row.get("recall")).strip() != "; ".join(rnums):
        out.append({"topic": "recall", "portfolio_value": row.get("recall"), "dossier_value": "; ".join(rnums),
                    "resolution": "use dossier recalls entity", "authoritative_source_file": Path(product_path).name})
    if row.get("regulatory") and ident.get("pma") and str(row.get("regulatory")) != str(ident.get("pma")):
        out.append({"topic": "regulatory", "portfolio_value": row.get("regulatory"), "dossier_value": ident.get("pma"),
                    "resolution": "use dossier identity/regulatory anchor", "authoritative_source_file": Path(product_path).name})
    return out


def _payload_for_product(p: dict[str, Any], query: str, matched_by: str, confidence: int) -> dict[str, Any]:
    raw = p["raw"]; ident = p["identity"]; slug = p["slug"]; pid = p["product_id"]; updated = raw.get("generated_at")
    sources = _source_list(raw); smap = {str(s["id"]): s for s in sources if s.get("id")}
    subject = pid

    def _prov(item: dict[str, Any], section: str, *, scope: str = "variant", default_grade: str = "C", subject_id: str | None = None) -> dict[str, Any]:
        sids = _src_ids(item.get("source_id") or item.get("source_ids") or item.get("sources") or item.get("source") or item.get("evidence_source"))
        if not sids:
            # section default sources
            defaults = {"specifications": ["S05", "S01"], "components": ["S05"], "competitors": [], "patents": ["S10"]}
            sids = [x for x in defaults.get(section, []) if x in smap]
        s0 = smap.get(sids[0]) if sids else None
        grade = _grade_code(item.get("evidence_grade") or item.get("grade") or default_grade)
        status_raw = item.get("status") or item.get("verification_status") or ""
        ver = item.get("verification_status") or _verification(grade, status_raw)
        return {"source_id": sids[0] if sids else None, "source_ids": sids,
                "source_url": (s0 or {}).get("url") or item.get("source_url"),
                "page_or_section": item.get("page_or_section") or item.get("page") or item.get("section") or item.get("locator"),
                "subject_id": subject_id or subject, "match_method": item.get("match_method") or f"flagship_json:{section}",
                "evidence_grade": grade, "verification_status": ver,
                "scope": item.get("scope") or item.get("applies_to") or scope, "observed_at": item.get("observed_at") or updated,
                "original_status": status_raw or None}

    specs = []
    for sp in raw.get("specifications") or []:
        if not isinstance(sp, dict): continue
        row = dict(sp); row.update(_prov(sp, "specifications", scope=str(sp.get("applies_to") or "variant"),
                                         subject_id=f"{slug}:spec:{sp.get('parameter')}"))
        specs.append(row)
    components = []
    for c in raw.get("system_components") or []:
        if not isinstance(c, dict): continue
        row = dict(c); row.update(_prov(c, "components", scope="system_component", subject_id=f"{slug}:component:{c.get('component')}")); components.append(row)
    fda_documents = []; original_pdfs = []
    pdf_types = ("premarket_technical_file", "ifu", "pma_supplement_ssed", "pma_supplement_approval_letter", "pma_supplement_ifu")
    official_types = pdf_types + ("pma_registry", "pma", "udi_registry", "recall", "classification", "postmarket_maude_analysis", "postmarket_maude", "pma_supplement")
    for s in sources:
        stype = str(s.get("source_type") or "").casefold(); url = str(s.get("url") or "")
        if stype in official_types or url.lower().endswith(".pdf") or "accessdata.fda.gov" in url:
            row = dict(s)
            row.update({"source_id": s["id"], "source_ids": [s["id"]] if s.get("id") else [], "source_url": url or None,
                        "page_or_section": None, "subject_id": pid, "match_method": "flagship_json:sources",
                        "evidence_grade": _grade_code(s.get("evidence_grade")), "verification_status": _verification(s.get("evidence_grade")),
                        "scope": "regulatory_document", "observed_at": updated})
            fda_documents.append(row)
            if stype in pdf_types or url.lower().endswith(".pdf"):
                original_pdfs.append(row)
    bench = []
    for b in raw.get("premarket_verification") or []:
        if not isinstance(b, dict): continue
        row = dict(b); row.update(_prov(b, "premarket_verification", scope=str(b.get("category") or "premarket_verification"),
                                         subject_id=f"{slug}:bench:{b.get('category')}")); bench.append(row)
    trials = []
    for t in raw.get("clinical_trials") or []:
        if not isinstance(t, dict): continue
        combined = " ".join(str(t.get(k) or "") for k in ("title", "design", "arms", "limitations")).casefold()
        scope = t.get("scope") or ("system_level_study" if ("system" in combined or t.get("acronym")) else "study")
        row = dict(t); row.update(_prov(t, "clinical_trials", scope=scope, subject_id=f"trial:{t.get('nct') or t.get('title')}")); trials.append(row)
    recalls = []
    _raw_recalls = raw.get("recalls") or []
    if isinstance(_raw_recalls, dict):
        _raw_recalls = _raw_recalls.get("result") or _raw_recalls.get("items") or []
    if not isinstance(_raw_recalls, list): _raw_recalls = []
    for rc in _raw_recalls:
        if not isinstance(rc, dict): continue
        row = dict(rc); row.update(_prov(rc, "recalls", scope="variant_exact", subject_id=f"recall:{rc.get('number')}")); recalls.append(row)
    patents = []
    for pat in raw.get("patent_candidates") or []:
        if not isinstance(pat, dict): continue
        row = dict(pat); row.update(_prov(pat, "patent_candidates", default_grade=str(pat.get("evidence_grade") or "E"), scope="company_candidate_patent",
                                          subject_id=f"patent:{pat.get('publication_number')}")); patents.append(row)
    publications = []
    for lit in raw.get("literature") or []:
        if not isinstance(lit, dict): continue
        row = dict(lit); row.update(_prov(lit, "literature", scope="publication", subject_id=f"publication:{lit.get('pmid') or lit.get('title')}")); publications.append(row)
    # MAUDE: keep scopes separate, never merge counts
    maude = []; pm = raw.get("postmarket_maude") if isinstance(raw.get("postmarket_maude"), dict) else {}
    if pm.get("total_at_query") is not None:
        item = {"label": "FARAWAVE brand broad query", "count": pm.get("total_at_query"), "search": pm.get("search"),
                "caveat": pm.get("caveat"), "sources": pm.get("sources"), "scope": "brand_broad_not_device_specific"}
        item.update(_prov({"sources": pm.get("sources") or ["S11"], "evidence_grade": "B", "scope": "brand_broad_not_device_specific"}, "postmarket_maude", default_grade="B", scope="brand_broad_not_device_specific", subject_id=f"{slug}:maude:brand_broad"))
        maude.append(item)
    m31 = pm.get("maude_31mm_analysis") if isinstance(pm.get("maude_31mm_analysis"), dict) else {}
    if m31.get("total") is not None:
        item = {k: m31.get(k) for k in ("query_brand", "retrieved", "total", "event_type", "year_counts", "top_product_problems", "caveats", "query_url")}
        item.update({"label": "FARAWAVE PULSED FIELD ABLATION CATHETER, 31MM brand-string query", "count": m31.get("total"), "scope": "brand_string_31mm_catheter_not_udi_specific"})
        item.update(_prov({"sources": ["S18"], "evidence_grade": "B", "scope": "brand_string_31mm_catheter_not_udi_specific"}, "postmarket_maude", default_grade="B", scope="brand_string_31mm_catheter_not_udi_specific", subject_id=f"{slug}:maude:brand_31mm"))
        maude.append(item)
    udi21 = m31.get("udi21_analysis") if isinstance(m31.get("udi21_analysis"), dict) else {}
    if udi21:
        item = {k: udi21.get(k) for k in ("retrieved", "n", "event_type", "year_counts", "lot_present", "recall_batch_direct_string_overlap", "recall_batch_overlap_caveat", "keyword_signals", "crack_record_detail", "death_records")}
        item.update({"label": "UDI-DI 00191506043148 exact MAUDE reports", "count": udi21.get("n"), "scope": "udi_exact_target"})
        item.update(_prov({"sources": ["S18"], "evidence_grade": "B", "scope": "udi_exact_target"}, "postmarket_maude", default_grade="B", scope="udi_exact_target", subject_id=f"{slug}:maude:udi_exact"))
        maude.append(item)
    if m31.get("any_udi") is not None:
        item = {"label": "MAUDE any-UDI query", "count": m31.get("any_udi"), "scope": "any_udi_not_device_exact"}
        item.update(_prov({"sources": ["S18"], "evidence_grade": "B", "scope": "any_udi_not_device_exact"}, "postmarket_maude", default_grade="B", scope="any_udi_not_device_exact", subject_id=f"{slug}:maude:any_udi"))
        maude.append(item)
    # Generic MAUDE shapes used by products 02-10 (postmarket_maude.total / scoped sub-objects)
    if not maude and isinstance(pm, dict):
        if pm.get("total") is not None or pm.get("count") is not None:
            item = {k: pm.get(k) for k in ("query", "total", "count", "event_type", "caveat", "sample_100") if k in pm}
            item.update({"label": str(pm.get("query") or "MAUDE query"), "count": pm.get("total", pm.get("count")), "scope": "reported_query_scope"})
            item.update(_prov({"sources": pm.get("sources") or ["S11"], "evidence_grade": "B", "scope": "reported_query_scope"}, "postmarket_maude", default_grade="B", scope="reported_query_scope", subject_id=f"{slug}:maude:reported"))
            maude.append(item)
        for _k, _v in pm.items():
            if not isinstance(_v, dict): continue
            _cnt = _v.get("total") if _v.get("total") is not None else (_v.get("count") if _v.get("count") is not None else _v.get("n"))
            if _cnt is None: continue
            item = {kk: _v.get(kk) for kk in ("query", "total", "count", "n", "event_type", "caveat", "caveats", "year_counts") if kk in _v}
            item.update({"label": str(_v.get("query") or _k), "count": _cnt, "scope": f"scope:{_k}"})
            item.update(_prov({"sources": _v.get("sources") or ["S11"], "evidence_grade": "B", "scope": f"scope:{_k}"}, "postmarket_maude", default_grade="B", scope=f"scope:{_k}", subject_id=f"{slug}:maude:{_k}"))
            maude.append(item)
    # Generic postmarket.maude fallback when postmarket_maude absent
    if not maude:
        pst = raw.get("postmarket") if isinstance(raw.get("postmarket"), dict) else {}
        pma = pst.get("maude") if isinstance(pst.get("maude"), dict) else {}
        _cnt = pma.get("total") if pma.get("total") is not None else (pma.get("count") if pma.get("count") is not None else pma.get("n"))
        if _cnt is not None:
            item = {kk: pma.get(kk) for kk in ("query", "total", "count", "n", "event_type", "caveat", "caveats") if kk in pma}
            item.update({"label": str(pma.get("query") or "MAUDE query"), "count": _cnt, "scope": "postmarket_maude_reported"})
            item.update(_prov({"sources": pst.get("sources") or ["S11"], "evidence_grade": "B", "scope": "postmarket_maude_reported"}, "postmarket_maude", default_grade="B", scope="postmarket_maude_reported", subject_id=f"{slug}:maude:reported"))
            maude.append(item)
    competitors = []
    landscape_notes = []
    for c in raw.get("competitors") or []:
        if not isinstance(c, dict): continue
        if not c.get("competitor"):
            if c.get("note"): landscape_notes.append(c.get("note"))
            continue
        row = dict(c); row.update(_prov(c, "competitors", scope="competitor_landscape", subject_id=f"{slug}:competitor:{c.get('competitor')}")); competitors.append(row)
    timeline = []
    for g in raw.get("generation_evolution") or []:
        if not isinstance(g, dict): continue
        row = dict(g); row.update(_prov(g, "generation_evolution", scope="technology_timeline", subject_id=f"{slug}:timeline:{g.get('label')}")); timeline.append(row)
    base_dir = Path(p["path"]).parent
    rp_file = base_dir / f"{slug}.research-package-v1.json"
    mi_file = base_dir / f"{slug}.media-index.json"
    rp = _load_json(rp_file) if rp_file.is_file() else None
    mi = _load_json(mi_file) if mi_file.is_file() else None
    rp_out = None
    if isinstance(rp, dict):
        rp_at = rp.get("generated_at") or updated
        def _doc_source(doc):
            d = str(doc or "")
            if not d: return None
            for _s in sources:
                if d.casefold() in (str(_s.get("url") or "") + " " + str(_s.get("title") or "")).casefold(): return _s
            return None
        def _rprov(item, section, scope, default_grade="C", subject_id=None, source_ids=None, source_id=None, source_url=None, page=None, grade=None, verification=None, observed=None):
            if source_ids is not None: sids = _src_ids(source_ids)
            else: sids = _src_ids(item.get("source_ids") or item.get("source") or item.get("sources"))
            s0 = smap.get(sids[0]) if sids else None
            g = _grade_code(grade if grade is not None else (item.get("evidence_grade") or item.get("grade") or default_grade))
            st = item.get("status") or item.get("result") or item.get("verification_status") or ""
            if page is None:
                page = item.get("page_or_section")
                if page is None and item.get("page") is not None: page = f"p.{item.get('page')}"
                if page is None and isinstance(item.get("key_pages"), list) and item["key_pages"]:
                    pg = [str(kp.get("page")) for kp in item["key_pages"] if isinstance(kp, dict) and kp.get("page") is not None]
                    if pg: page = "p." + ",".join(pg)
            return {"source_id": source_id or (sids[0] if sids else None), "source_ids": sids,
                    "source_url": source_url or (s0 or {}).get("url") or item.get("url"), "page_or_section": page,
                    "subject_id": subject_id or subject, "match_method": f"flagship_research_package:{section}",
                    "evidence_grade": g, "verification_status": verification or _verification(g, st),
                    "scope": item.get("scope") or scope, "observed_at": observed or rp_at, "original_status": st or None}
        key_params = []
        for kp in rp.get("key_parameters") or []:
            if not isinstance(kp, dict): continue
            row = dict(kp); row.update(_rprov(kp, "key_parameters", "variant", subject_id=f"{slug}:rp_param:{kp.get('parameter')}")); key_params.append(row)
        rp_comps = []
        for c in rp.get("components") or []:
            if not isinstance(c, dict): continue
            row = dict(c); row.update(_rprov(c, "components", str(c.get("relation") or "component"), subject_id=f"{slug}:rp_component:{c.get('component')}")); rp_comps.append(row)
        rp_docs = []
        for d in rp.get("fda_documents") or []:
            if not isinstance(d, dict): continue
            row = dict(d); _s = _doc_source(d.get("doc_id")) or {}; _url = d.get("url"); _type = str(d.get("type") or "")
            row.update(_rprov(d, "fda_documents", "regulatory_document", default_grade="A", subject_id=f"{slug}:rp_doc:{d.get('doc_id')}",
                              source_ids=[_s.get("id")] if _s.get("id") else [], source_id=d.get("doc_id") or _s.get("id"),
                              source_url=_url or _s.get("url"), verification="confirmed" if _type in ("approval_letter", "ifu", "ssed", "pma_supplement") else ("supported" if d.get("pages") else "unknown")))
            rp_docs.append(row)
        rp_bench = []
        for b in rp.get("engineering_verification") or []:
            if not isinstance(b, dict): continue
            row = dict(b); _doc = b.get("doc"); _s = _doc_source(_doc) or {}
            row.update(_rprov(b, "engineering_verification", "bench_nonclinical", default_grade=str(b.get("grade") or "A"),
                              subject_id=f"{slug}:rp_bench:{b.get('test')}", source_ids=[_s.get("id")] if _s.get("id") else [],
                              source_id=_doc or _s.get("id"), source_url=_s.get("url"),
                              page=(f"p.{b.get('page')}" if b.get("page") is not None else None), grade=str(b.get("grade") or "A")))
            rp_bench.append(row)
        rp_clin = []
        ce = rp.get("clinical_evidence") if isinstance(rp.get("clinical_evidence"), dict) else {}
        for name, val in ce.items():
            if not isinstance(val, dict): continue
            sids = set()
            for sub in val.values():
                if isinstance(sub, dict): sids.update(_src_ids(sub.get("source_ids") or sub.get("source")))
            sids.update(_src_ids(val.get("source_ids") or val.get("source")))
            grade = val.get("grade") or ""
            if not grade:
                for sub in val.values():
                    if isinstance(sub, dict) and sub.get("grade"): grade = sub.get("grade"); break
            row = {"name": name, **val}
            row.update(_rprov({"source_ids": sorted(sids), "grade": grade or "A/B", "scope": val.get("scope") or "clinical_evidence"},
                              "clinical_evidence", str(val.get("scope") or "clinical_evidence"), default_grade=str(grade or "A/B"),
                              subject_id=f"trial:{val.get('nct') or name}", source_ids=sorted(sids), grade=str(grade or "A/B")))
            rp_clin.append(row)
        rp_pubs = []
        pubs = rp.get("publications") if isinstance(rp.get("publications"), dict) else {}
        for tier, items in pubs.items():
            for it in items or []:
                if not isinstance(it, dict): continue
                row = {"tier": tier, **it}; row.update(_rprov(it, "publications", f"publication_{tier}", subject_id=f"publication:{it.get('pmid') or it.get('title')}")); rp_pubs.append(row)
        rp_pat = []
        for it in rp.get("patents") or []:
            if not isinstance(it, dict): continue
            row = dict(it); row.update(_rprov(it, "patents", "company_candidate_patent", default_grade=str(it.get("grade") or "B"),
                                              subject_id=f"patent:{it.get('publication_number')}", source_url=it.get("url"))); rp_pat.append(row)
        rp_post = {}
        for scope_name, val in (rp.get("postmarket") or {}).items():
            if not isinstance(val, dict): continue
            cnt = val.get("total") if val.get("total") is not None else (val.get("n") if val.get("n") is not None else val.get("count"))
            row = dict(val); row.update({"scope_name": scope_name, "count": cnt})
            row.update(_rprov(val, "postmarket", f"research_package_postmarket:{scope_name}", default_grade="B", subject_id=f"{slug}:rp_postmarket:{scope_name}")); rp_post[scope_name] = row
        rp_out = {"schema": rp.get("schema"), "generated_at": rp_at, "contract_compatibility": rp.get("contract_compatibility"),
                  "executive_summary_zh": rp.get("executive_summary_zh"), "technical_intro_zh": rp.get("technical_intro_zh"),
                  "key_parameters": key_params, "components": rp_comps, "technology_timeline": rp.get("technology_timeline") or [],
                  "fda_documents": rp_docs, "engineering_verification": rp_bench, "clinical_evidence": rp_clin, "publications": rp_pubs,
                  "patents": rp_pat, "postmarket": rp_post, "competitor_comparison": rp.get("competitor_comparison") or [],
                  "rd_takeaways": rp.get("rd_takeaways") or [], "rd_questions": rp.get("rd_questions") or [],
                  "boundaries": rp.get("boundaries") or [], "unknowns": rp.get("unknowns") or [], "conflicts": rp.get("conflicts") or [],
                  "media_index_ref": rp.get("media_index_ref"), "presentation_tiers": rp.get("presentation_tiers") or {}}
    mi_out = None
    if isinstance(mi, dict):
        assets = mi.get("assets") if isinstance(mi.get("assets"), list) else []
        mi_out = {"schema": mi.get("schema"), "generated_at": mi.get("generated_at"), "asset_count": len(assets), "assets": assets, "rules": mi.get("rules") or []}
    data_conflicts = _portfolio_conflicts(slug, raw, p["path"])
    scope_notes: list[str] = []
    if p["aliases"].get("target_variant_note"):
        scope_notes.append(p["aliases"]["target_variant_note"])
    reg = raw.get("regulatory") if isinstance(raw.get("regulatory"), dict) else {}
    if ident.get("pma"):
        scope_notes.append(f"监管范围：PMA {ident.get('pma')} 为系统/家族级监管资料（RegulatorySubmission）；不应当表述为该具体型号独立批准。")
    if trials:
        scope_notes.append("临床试验：ADVENT 等系统级研究不等同于 31 mm 单型号独立临床结果。")
    if udi21:
        scope_notes.append("MAUDE：21 条为 UDI-DI 精确匹配报告；862 条为 31MM 品牌串；5665 条为 FARAWAVE 宽口径。三者口径不同不可相加，均为报告数非发生率/故障率。")
    elif maude:
        scope_notes.append("MAUDE：按 JSON 中已报告查询口径分开展示；报告数不是发生率/故障率，非目标型号特异口径已注明统计口径。")
    if patents:
        scope_notes.append("专利：候选专利不代表已确认用于本型号内部实现；需权利要求/原文核实。")
    if rp_out:
        scope_notes.append("结构化技术档案与媒体索引已合并；页码级证据仅在技术档案提供页码时展示。")
    if data_conflicts:
        scope_notes.append("组合索引与专项档案存在口径冲突（" + ", ".join(str(c.get("topic")) for c in data_conflicts) + "）；本 payload 以专项 JSON 为准并保留冲突记录。")
    sources_public = [dict(s) for s in sources]
    coverage = [dict(x) for x in (raw.get("coverage_matrix") or []) if isinstance(x, dict)]
    unknowns = [str(x) for x in (raw.get("unknowns") or [])]
    conflicts = [dict(x) for x in (raw.get("conflicts") or []) if isinstance(x, dict)]
    return {"schema": SCHEMA, "status": "resolved", "query": query, "slug": slug, "product_id": pid,
            "matched_by": matched_by, "confidence": confidence, "title_zh": p["title_zh"], "title_en": p["title_en"],
            "research_updated_at": updated, "schema_version": raw.get("schema_version"), "source_file": Path(p["path"]).name,
            "identity": ident,
            "scope_notes": scope_notes,
            "data_conflicts": data_conflicts,
            "sections": {
                "specifications": specs, "components": components, "fda_documents": fda_documents, "original_pdfs": original_pdfs,
                "bench_tests": bench, "clinical_trials": trials, "publications": publications, "patents": patents,
                "maude": maude, "recalls": recalls, "competitors": competitors, "competitor_landscape_notes": landscape_notes,
                "technology_timeline": timeline, "regulatory": reg, "indications": raw.get("indications") or {},
                "regulatory_s007": raw.get("regulatory_s007") or {}, "components_materials": raw.get("components_materials") or {},
                "technology_principle": raw.get("technology_principle") or {}, "workflow": raw.get("workflow") or [],
                "sources": sources_public, "coverage_matrix": coverage, "unknowns": unknowns, "conflicts": conflicts,
                "data_status": raw.get("status"), "coverage": raw.get("coverage_matrix") or [],
                "research_package": rp_out, "media_index": mi_out, "data_conflicts": data_conflicts,
            },
            "counts": {"specifications": len(specs), "components": len(components), "fda_documents": len(fda_documents),
                       "original_pdfs": len(original_pdfs), "bench_tests": len(bench), "clinical_trials": len(trials),
                       "publications": len(publications), "patents": len(patents), "maude_scopes": len(maude),
                       "recalls": len(recalls), "competitors": len(competitors), "sources": len(sources),
                       "unknowns": len(unknowns), "conflicts": len(conflicts),
                       "research_package": 1 if rp_out else 0, "rp_documents": len(rp_out["fda_documents"]) if rp_out else 0,
                       "rp_bench_tests": len(rp_out["engineering_verification"]) if rp_out else 0,
                       "rp_rd_questions": len(rp_out["rd_questions"]) if rp_out else 0, "media_assets": mi_out["asset_count"] if mi_out else 0},
            "candidates": [_product_candidate_row(p)], "excluded": []}


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _safe_url(url: Any) -> str:
    u = str(url or "").strip()
    return u if u.startswith(("http://", "https://")) else ""


def _link(source_url: Any, source_id: Any = None, label: str = "来源") -> str:
    u = _safe_url(source_url)
    if u:
        return f'<a href="{_esc(u)}" rel="noreferrer noopener" target="_blank">{_esc(label)}</a>'
    return f'<span class="muted">{_esc(source_id or label)}</span>'


_SCOPE_LABELS = {
    "variant": "具体型号", "variant_exact": "具体型号精确匹配", "reported_query_scope": "已报告查询口径",
    "bench_nonclinical": "台架 / 非临床验证", "clinical_evidence": "临床证据", "engineering_verification": "工程验证",
    "postmarket": "上市后监测", "postmarket_maude": "上市后 MAUDE", "brand_broad_not_device_specific": "宽口径品牌",
    "brand_string_31mm_catheter_not_udi_specific": "31MM 品牌串", "udi_exact_target": "UDI 精确",
    "any_udi_not_device_exact": "任意 UDI", "scope:g4_system": "G4 系统", "scope:g4_delivery": "G4 输送",
    "scope:broad_brand_query": "宽口径品牌", "scope:legacy_delivery": "legacy 输送",
    "system_family": "系统 / 家族级", "model_specific": "具体型号",
}
_VERIFY_LABELS = {"confirmed": "已核实", "verified": "已核实", "supported": "有来源支持", "fact": "已披露事实",
                  "candidate": "候选（待核实）", "hypothesis": "候选（待核实）", "conflict": "存在来源差异",
                  "conflicting": "存在来源差异", "unknown": "未公开 / 待核实", "pending": "待核实"}
_MATCH_LABELS = {"device_page_ref": "产品页精确匹配", "udi_di": "UDI-DI 精确匹配", "udi_exact_target": "UDI 精确匹配",
                 "ref": "型号 / REF 匹配", "title_zh": "中文标题匹配", "title_zh_fallback": "中文标题匹配",
                 "k_number": "510(k) 号匹配", "pma": "PMA 号匹配", "slug": "档案标识匹配", "brand": "品牌匹配"}
_TYPE_LABELS = {"official_product_page": "官方产品页", "ifu": "FDA 使用说明书（IFU）",
                "premarket_technical_file": "上市前技术文件", "pma_supplement_ssed": "PMA SSED",
                "pma_supplement_approval_letter": "PMA 批准函", "pma_supplement_ifu": "PMA IFU",
                "fda_510k": "FDA 510(k)", "fda_pma": "FDA PMA", "openfda_udi": "FDA UDI", "openfda_maude": "FDA MAUDE",
                "pubmed": "PubMed 论文", "doi": "DOI 论文", "patent": "专利", "clinical_trial": "临床试验", "web": "网页", "vendor": "厂商资料"}
_RELATION_LABELS = {"direct": "直接相关", "indirect": "间接相关", "related": "相关", "seed": "种子文献",
                    "same_device": "同型号", "family": "系统 / 家族级", "broad": "宽口径", "none": "—"}
_EVENT_LABELS = {"injury": "伤害", "malfunction": "故障", "death": "死亡", "other": "其他", "no answer": "未报告", "unknown": "未报告"}
_IDENTITY_LABELS = {"manufacturer": "制造商", "brand": "品牌", "product_family": "产品族", "specific_model": "具体型号",
                    "ref": "型号 / REF", "udi_di": "UDI-DI", "pma": "PMA", "product_code": "产品代码",
                    "recall": "召回", "clinical_trial": "临床试验"}


def _is_ascii_code(s: str) -> bool:
    return bool(s) and all((c.isascii() and (c.isalnum() or c in ":_-./ ")) for c in s) and any(c.isalpha() for c in s)


def _scope_zh(value: Any) -> str:
    s = str(value or "").strip()
    if not s: return ""
    if s in _SCOPE_LABELS: return _SCOPE_LABELS[s]
    if s.startswith("research_package_postmarket:"):
        tail = s.split(":", 1)[1]
        return "研究资料 · 上市后" + (("：" + tail) if tail else "")
    if s.startswith("scope:"):
        return _SCOPE_LABELS.get(s, "专项统计口径")
    return s if not _is_ascii_code(s) else "已注明统计口径"


def _verify_zh(value: Any) -> str:
    s = str(value or "").strip()
    low = s.lower()
    if low in _VERIFY_LABELS: return _VERIFY_LABELS[low]
    if "vendor" in low: return "厂商声明（待独立核实）"
    if "fact" in low: return "已披露事实"
    if "conflict" in low: return "存在来源差异"
    if "candidate" in low or "hypothesis" in low: return "候选（待核实）"
    if "unknown" in low: return "未公开 / 待核实"
    return "待核实" if _is_ascii_code(s) else s


def _matched_by_zh(value: Any) -> str:
    s = str(value or "").strip()
    if s in _MATCH_LABELS: return _MATCH_LABELS[s]
    if s.lower() in _MATCH_LABELS: return _MATCH_LABELS[s.lower()]
    return "档案匹配" if _is_ascii_code(s) else (s or "—")


def _source_type_zh(value: Any) -> str:
    s = str(value or "").strip()
    if s.lower() in _TYPE_LABELS: return _TYPE_LABELS[s.lower()]
    return "已登记来源" if _is_ascii_code(s) else s


def _relation_zh(value: Any) -> str:
    s = str(value or "").strip()
    return _RELATION_LABELS.get(s.lower(), s if not _is_ascii_code(s) else "相关线索")


def _publisher_zh(value: Any) -> str:
    s = str(value or "")
    s = (s.replace("vendor operator manual", "厂商操作手册").replace("vendor brochure", "厂商宣传册")
          .replace("vendor document", "厂商文件").replace("vendor/professional", "厂商 / 专业机构")
          .replace("(vendor)", "（厂商）").replace("(manufacturer)", "（制造商）").replace("(regulator)", "（监管机构）"))
    return s.replace("vendor", "厂商")


def _event_type_zh(value: Any) -> str:
    if isinstance(value, dict):
        return "、".join(f"{_EVENT_LABELS.get(str(k).lower(), str(k))} {v}" for k, v in value.items())
    return str(value or "")


def _status_zh(value: Any) -> str:
    s = str(value or "").strip()
    m = {"active": "有效", "approved": "已批准", "cleared": "已批准", "pending": "待核实", "recalled": "已召回",
         "terminated": "已终止", "completed": "已完成", "withdrawn": "已撤回", "covered": "已覆盖", "missing": "未覆盖",
         "available": "可用", "unavailable": "不可用", "supported": "有来源支持", "confirmed": "已核实",
         "candidate": "候选（待核实）", "unknown": "未公开 / 待核实"}
    low = s.lower()
    if low in m: return m[low]
    if "do not use vendor claims" in low: return "未经同等证据等级核实，不采用厂商声明"
    if "pending" in low and "head-to-head" in low: return "待核实：本轮无经核实的头对头数据"
    if "vendor" in low: return "厂商声明（待独立核实）"
    return "已登记" if _is_ascii_code(s) else s


def _note_zh(value: Any) -> str:
    s = str(value or "")
    s = (s.replace("非目标型号特异口径已标注 scope", "非目标型号特异口径已注明统计口径")
          .replace("标注 scope", "注明统计口径").replace("research-package-v1", "研究资料")
          .replace("ROLE01 研究包", "旗舰研究资料").replace("ROLE01", "旗舰研究资料")
          .replace("compatibility per vendor/product page", "兼容性依据厂商 / 产品页").replace("per vendor/product page", "依据厂商 / 产品页"))
    return s.replace("vendor", "厂商")


def _resolution_zh(value: Any) -> str:
    s = str(value or "").strip()
    m = {"use dossier postmarket_maude scoped counts; do not use portfolio placeholder": "以专项档案的上市后分口径计数为准；不采用组合索引占位值",
         "dossier scoped counts remain authoritative; portfolio is a derived summary": "专项档案分口径计数为准；组合索引仅为派生摘要",
         "use dossier sources list; portfolio count is derived": "以专项档案来源清单为准；组合索引计数为派生值",
         "use dossier recalls entity": "以专项档案召回记录为准",
         "use dossier identity/regulatory anchor": "以专项档案身份 / 监管锚点为准"}
    return m.get(s, s if not _is_ascii_code(s) else "以专项档案为准")


def _prov_html(item: dict[str, Any]) -> str:
    parts = []
    if item.get("evidence_grade"): parts.append("证据等级 " + _esc(str(item.get("evidence_grade")).upper()))
    if item.get("verification_status"): parts.append("核实状态：" + _esc(_verify_zh(item.get("verification_status"))))
    if item.get("scope"): parts.append("统计口径：" + _esc(_scope_zh(item.get("scope"))))
    if item.get("source_id"): parts.append("来源编号：" + _esc(item.get("source_id")))
    return " · ".join(parts)


def render_flagship_summary(res: dict[str, Any] | None) -> str:
    if not isinstance(res, dict) or res.get("status") != "resolved": return ""
    c = res.get("counts") or {}; ident = res.get("identity") or {}
    maude = res.get("sections", {}).get("maude") or []
    m_parts = []
    for m in maude:
        if m.get("count") is not None:
            label = _scope_zh(m.get("scope"))
            m_parts.append(f"{_esc(label)} {_esc(m.get('count'))} 条")
    trials = res.get("sections", {}).get("clinical_trials") or []
    trial_txt = f"{len(trials)} 项系统级/研究" if trials else "0 项已录入"
    return ('<div class="flagship-summary" style="border:1px solid #c8d6e5;padding:8px 12px;margin:8px 0;border-radius:6px">'
            f'<b>旗舰深度研究证据</b> · 更新 {_esc(res.get("research_updated_at") or "未知")} · 关联方式：{_esc(_matched_by_zh(res.get("matched_by")))}'
            f'<ul class="small" style="margin:6px 0 2px 18px">'
            f'<li><b>规格</b> {len(res.get("sections", {}).get("specifications") or [])} 条；'
            f'<b>系统/家族级监管</b> {_esc(ident.get("pma") or "—")}；<b>召回</b> {len(res.get("sections", {}).get("recalls") or [])} 条；'
            f'<b>临床试验</b> {_esc(trial_txt)}；<b>论文</b> {len(res.get("sections", {}).get("publications") or [])} 篇；'
            f'<b>候选专利</b> {len(res.get("sections", {}).get("patents") or [])} 条；<b>来源</b> {c.get("sources", 0)} 条</li>'
            + (f'<li><b>MAUDE 分口径</b>：{_esc("；".join(m_parts))}（报告数，不是故障率/发生率）</li>' if m_parts else "")
            + '<li class="muted">下方旧 UDI/510(k) 索引段落仅统计旧 510(k) 登记链，与上列旗舰证据范围不同；旗舰结论以上方为准。</li>'
            '</ul></div>')


def render_flagship_html(res: dict[str, Any] | None, *, compact: bool = False) -> str:
    if not isinstance(res, dict): return ""
    status = res.get("status")
    if status == "ambiguous":
        rows = "".join(f'<li><a href="/device?query={_esc(c.get("udi_di") or c.get("ref") or "")}">{_esc(c.get("title_zh") or c.get("slug"))}</a>'
                       f' {_esc(c.get("ref") or "")} {_esc(c.get("udi_di") or "")}</li>' for c in res.get("candidates") or [])
        return f'<section class="flagship-evidence" id="flagship-evidence"><h2>旗舰深度研究证据</h2><p class="small">{_esc(res.get("note") or "多个候选，请精确选择")}</p><ul>{rows}</ul></section>'
    if status == "variant_excluded":
        rows = "".join(f'<li>{_esc(x.get("ref") or "")} {_esc(x.get("udi_di") or "")} — {_esc(x.get("reason") or "")}</li>' for x in res.get("excluded") or [])
        return f'<section class="flagship-evidence" id="flagship-evidence"><h2>旗舰深度研究证据</h2><p class="small">{_esc(res.get("note") or "")}</p><ul>{rows}</ul></section>'
    if status != "resolved": return ""
    s = res.get("sections") or {}; ident = res.get("identity") or {}; counts = res.get("counts") or {}
    if compact:
        return (f'<section class="flagship-evidence" id="flagship-evidence" style="border:1px solid #c8d6e5;padding:8px 12px;margin:8px 0;border-radius:6px">'
                f'<b>旗舰档案候选</b>：{_esc(res.get("title_zh"))} · REF {_esc(ident.get("ref") or "—")} · UDI-DI {_esc(ident.get("udi_di") or "—")}'
                f' · <a href="/device?query={_esc(ident.get("udi_di") or ident.get("ref") or "")}">查看精确 31 mm 档案 →</a>'
                + (f'<div class="small muted">{_esc(res["scope_notes"][0])}</div>' if res.get("scope_notes") else "")
                + '</section>')
    parts = ['<section class="flagship-evidence" id="flagship-evidence" style="border:1px solid #c8d6e5;padding:10px 14px;margin:12px 0;border-radius:8px">']
    parts.append(f'<h2 style="margin-top:4px">旗舰深度研究证据 · {_esc(res.get("title_zh"))}</h2>')
    parts.append(f'<p class="small muted">已核验档案 · 更新 {_esc(res.get("research_updated_at") or "未知")} · 关联方式：{_esc(_matched_by_zh(res.get("matched_by")))} · 来源 {counts.get("sources", 0)} 条</p>')
    if res.get("scope_notes"):
        parts.append('<div class="gap" style="font-size:0.92em"><b>适用范围与口径（先读）</b><ul style="margin:4px 0 4px 18px">' + "".join(f'<li>{_esc(_note_zh(n))}</li>' for n in res["scope_notes"]) + '</ul></div>')
    if res.get("identity"):
        parts.append('<p class="small"><b>精确身份</b>：' + " · ".join(f'{_esc(_IDENTITY_LABELS.get(k, k))}: <code>{_esc(v)}</code>' for k, v in res["identity"].items() if k in ("manufacturer", "brand", "product_family", "specific_model", "ref", "udi_di", "pma", "product_code", "recall", "clinical_trial")) + '</p>')
    rp = s.get("research_package") if isinstance(s.get("research_package"), dict) else None
    mi = s.get("media_index") if isinstance(s.get("media_index"), dict) else None
    if rp:
        parts.append('<h3>结构化技术档案（前端可读）</h3>')
        if rp.get("executive_summary_zh"):
            parts.append(f'<p class="small">{_esc(rp.get("executive_summary_zh"))}</p>')
        if rp.get("rd_questions"):
            parts.append('<details open><summary class="small"><b>研发问题（' + str(len(rp.get("rd_questions"))) + '）</b></summary><ul class="small">')
            for q in rp.get("rd_questions") or []:
                if not isinstance(q, dict): continue
                parts.append(f'<li><b>{_esc(q.get("question"))}</b><br>{_esc(q.get("core_finding"))}<br><span class="muted">研发含义：{_esc(q.get("rd_implication"))} · 限制：{_esc(q.get("limitations"))} · 来源：{_esc(", ".join(str(x) for x in (q.get("source_ids") or [])))}</span></li>')
            parts.append('</ul></details>')
        if rp.get("rd_takeaways"):
            parts.append('<details><summary class="small">研发要点（' + str(len(rp.get("rd_takeaways"))) + '）</summary><ul class="small">' + "".join(f'<li>{_esc(x)}</li>' for x in rp.get("rd_takeaways") or []) + '</ul></details>')
        if rp.get("boundaries"):
            parts.append('<details><summary class="small">证据边界（' + str(len(rp.get("boundaries"))) + '）</summary><ul class="small">' + "".join(f'<li>{_esc(x)}</li>' for x in rp.get("boundaries") or []) + '</ul></details>')
        if rp.get("fda_documents"):
            parts.append('<details><summary class="small">技术档案 · FDA 原始文件（' + str(len(rp.get("fda_documents"))) + '，含页级定位）</summary><table class="small"><thead><tr><th>文件</th><th>类型</th><th>页</th><th>证据</th></tr></thead><tbody>')
            for d in rp.get("fda_documents") or []:
                parts.append(f'<tr><td>{_link(d.get("source_url") or d.get("url"), d.get("source_id"), label=(d.get("doc_id") or d.get("source_id") or "文件"))}</td><td>{_esc(_source_type_zh(d.get("type")))}</td><td>{_esc(d.get("page_or_section") or (str(d.get("pages")) + " 页" if d.get("pages") is not None else ""))}</td><td>{_esc(_prov_html(d))}</td></tr>')
            parts.append('</tbody></table></details>')
        if rp.get("engineering_verification"):
            parts.append('<details><summary class="small">技术档案 · 工程验证（' + str(len(rp.get("engineering_verification"))) + '，含页码）</summary><ul class="small">')
            for b in rp.get("engineering_verification") or []:
                parts.append(f'<li><b>{_esc(b.get("test"))}</b> — {_esc(b.get("result"))} <span class="muted">· {_esc(b.get("doc"))} {_esc(b.get("page_or_section") or "")} · {_esc(b.get("acceptance") or "")} · {_esc(_prov_html(b))}</span></li>')
            parts.append('</ul></details>')
        if rp.get("clinical_evidence"):
            parts.append('<details><summary class="small">技术档案 · 临床证据（' + str(len(rp.get("clinical_evidence"))) + '）</summary><ul class="small">')
            for c in rp.get("clinical_evidence") or []:
                parts.append(f'<li><b>{_esc(c.get("name"))}</b> {_esc(c.get("nct") or "")} — {_esc(c.get("design") or "")} <span class="muted">· 统计口径：{_esc(_scope_zh(c.get("scope")))} · {_esc(_prov_html(c))}</span></li>')
            parts.append('</ul></details>')
        if mi:
            parts.append(f'<details><summary class="small">媒体资产索引（{mi.get("asset_count", 0)}）</summary><ul class="small">')
            for a in mi.get("assets") or []:
                if not isinstance(a, dict): continue
                parts.append(f'<li>{_esc(a.get("id") or a.get("asset_id") or "")} · {_esc(a.get("title") or a.get("caption") or a.get("kind") or "")} · {_link(a.get("url") or a.get("source_url"), a.get("id"), label="媒体来源")}</li>')
            parts.append('</ul></details>')
    # Specifications
    specs = s.get("specifications") or []
    parts.append('<h3>技术规格（' + str(len(specs)) + '）</h3>')
    if specs:
        parts.append('<table class="small"><thead><tr><th>参数</th><th>值</th><th>适用型号/条件</th><th>证据</th><th>来源</th></tr></thead><tbody>')
        for sp in specs:
            unit = f" {sp.get('unit')}" if sp.get("unit") else ""
            parts.append(f'<tr><td>{_esc(sp.get("parameter"))}</td><td><b>{_esc(sp.get("value"))}{_esc(unit)}</b></td>'
                         f'<td>{_esc(sp.get("applies_to") or "")}<br><span class="muted">{_esc(sp.get("condition") or "")}</span></td>'
                         f'<td>{_esc(_prov_html(sp))}</td><td>{_link(sp.get("source_url"), sp.get("source_id"))}</td></tr>')
        parts.append('</tbody></table>')
    else:
        parts.append('<p class="small muted">该产品尚无已核验技术规格条目（不伪造）。</p>')
    # components
    comps = s.get("components") or []
    if comps:
        parts.append('<h3>产品组件与配套关系</h3><ul class="small">' + "".join(f'<li><b>{_esc(c.get("component"))}</b> — {_esc(_note_zh(c.get("role")))} <span class="muted">({_esc(_prov_html(c))})</span></li>' for c in comps) + '</ul>')
    # FDA docs
    docs = s.get("fda_documents") or []; pdfs = s.get("original_pdfs") or []
    if docs:
        parts.append(f'<h3>FDA 监管文件 / 原始 PDF（{len(pdfs)} 份可打开原件）</h3><ul class="small">')
        for d in docs:
            parts.append(f'<li>{_esc(d.get("source_id") or "")} · {_link(d.get("url"), d.get("source_id"), label=(d.get("title") or "打开原件"))} <span class="muted">· {_esc(_source_type_zh(d.get("source_type")))} · 证据等级 {_esc(str(d.get("evidence_grade") or "").upper())}</span></li>')
        parts.append('</ul>')
    # bench
    bench = s.get("bench_tests") or []
    if bench:
        parts.append('<h3>台架 / 工程 / 临床前验证</h3><ul class="small">' + "".join(f'<li><b>{_esc(b.get("category"))}</b> [证据等级 {_esc(str(b.get("grade") or b.get("evidence_grade") or "").upper())} · {_esc(_status_zh(b.get("status") or b.get("verification_status")))}] {_esc(b.get("evidence"))}</li>' for b in bench) + '</ul>')
    # trials
    trials = s.get("clinical_trials") or []
    if trials:
        parts.append('<h3>临床试验（注意范围）</h3><ul class="small">')
        for tr in trials:
            parts.append(f'<li><b>{_esc(tr.get("nct"))} {_esc(tr.get("acronym") or "")}</b> — {_esc(tr.get("title"))}'
                         f' <span class="muted">[{_esc(tr.get("status"))}; 入组 {_esc(tr.get("enrollment"))}]</span>'
                         f'<br><span class="muted">统计口径：{_esc(_scope_zh(tr.get("scope")))} · {_esc(tr.get("limitations") or "")} · {_esc(_prov_html(tr))}</span></li>')
        parts.append('</ul>')
    # MAUDE
    maude = s.get("maude") or []
    if maude:
        parts.append('<h3>MAUDE 上市后报告（分口径，禁止相加；报告数非发生率/故障率）</h3><ul class="small">')
        for m in maude:
            extra = ""
            if m.get("event_type"): extra += f" · 事件类型：{_esc(_event_type_zh(m.get('event_type')))}"
            if m.get("caveat"): extra += f" · 口径说明：{_esc(_note_zh(m.get('caveat')))}"
            if m.get("caveats"): extra += f" · 口径说明：{_esc(_note_zh('; '.join(str(x) for x in m.get('caveats') or [])))}"
            parts.append(f'<li><b>{_esc(m.get("label"))}</b>：<b>{_esc(m.get("count"))}</b> 条 <span class="muted">· 统计口径：{_esc(_scope_zh(m.get("scope")))} · {_esc(_prov_html(m))}{extra}</span></li>')
        parts.append('</ul>')
    # recalls
    recalls = s.get("recalls") or []
    if recalls:
        parts.append('<h3>召回记录</h3><ul class="small">')
        for r in recalls:
            parts.append(f'<li><b>{_esc(r.get("number"))}</b> · {_esc(_status_zh(r.get("status")))} · UDI-DI {_esc(r.get("udi_di"))} · 发起 {_esc(r.get("event_date_initiated"))} · {_esc(r.get("reason"))}'
                         f' <span class="muted">（{_esc(r.get("firm"))}；批次 {_esc(", ".join(r.get("batch_numbers") or [])[:120])}；{_esc(_prov_html(r))}）</span></li>')
        parts.append('</ul>')
    # patents
    patents = s.get("patents") or []
    if patents:
        parts.append('<h3>专利（候选，不等于已确认采用）</h3><ul class="small">')
        for p in patents:
            parts.append(f'<li><b>{_esc(p.get("publication_number"))}</b> — {_esc(p.get("title"))} <span class="muted">· {_esc(p.get("assignee") or "")} · {_esc(_status_zh(p.get("status")))} · {_esc(_prov_html(p))}</span></li>')
        parts.append('</ul>')
    # publications
    pubs = s.get("publications") or []
    if pubs:
        parts.append('<h3>论文</h3><ul class="small">')
        for p in pubs:
            pmid = p.get("pmid"); link = f'<a href="https://pubmed.ncbi.nlm.nih.gov/{_esc(pmid)}/" target="_blank" rel="noopener">PMID {_esc(pmid)}</a>' if pmid else _esc(p.get("source_id") or "来源")
            parts.append(f'<li>{link} — {_esc(p.get("title"))} <span class="muted">· {_esc(p.get("journal") or "")} · {_esc(_relation_zh(p.get("relation")))} · {_esc(_prov_html(p))}</span></li>')
        parts.append('</ul>')
    # competitors
    comp = s.get("competitors") or []
    if comp:
        parts.append('<h3>竞品 / 技术路线（同口径比较线索，非头对头结论）</h3><ul class="small">')
        for c in comp:
            parts.append(f'<li><b>{_esc(c.get("competitor"))}</b> — {_esc(_status_zh(c.get("status")))} <span class="muted">· PMA {_esc(c.get("pma") or "")} · {_esc(_prov_html(c))}</span></li>')
        parts.append('</ul>')
    # timeline
    tl = s.get("technology_timeline") or []
    if tl:
        parts.append('<h3>技术演进时间线</h3><ul class="small">' + "".join(f'<li><b>{_esc(g.get("label"))}</b> — {_esc(_relation_zh(g.get("relation")))} <span class="muted">(证据等级 {_esc(str(g.get("grade") or "").upper())})</span></li>' for g in tl) + '</ul>')
    # conflicts/unknowns
    dcon = s.get("data_conflicts") or res.get("data_conflicts") or []
    if dcon:
        parts.append('<h3>组合索引 vs 专项档案对账</h3><ul class="small">' + "".join(f'<li><b>{_esc(c.get("topic"))}</b>：组合索引 {_esc(c.get("portfolio_value"))} → 专项档案 {_esc(c.get("dossier_value"))}（{_esc(_resolution_zh(c.get("resolution")))}）</li>' for c in dcon) + '</ul>')
    conflicts = s.get("conflicts") or []; unknowns = s.get("unknowns") or []
    if conflicts:
        parts.append('<h3>冲突与口径保留</h3><ul class="small">' + "".join(f'<li><b>{_esc(c.get("topic"))}</b>: {_esc(c.get("detail"))}</li>' for c in conflicts) + '</ul>')
    if unknowns:
        parts.append('<details><summary class="small">未知项（' + str(len(unknowns)) + '）</summary><ul class="small">' + "".join(f'<li>{_esc(x)}</li>' for x in unknowns) + '</ul></details>')
    cov = s.get("coverage_matrix") or []
    if cov:
        parts.append('<details><summary class="small">研究覆盖矩阵（' + str(len(cov)) + '）</summary><table class="small"><thead><tr><th>来源</th><th>状态</th><th>结果</th></tr></thead><tbody>')
        for c in cov:
            parts.append(f'<tr><td>{_esc(c.get("source"))}</td><td>{_esc(_status_zh(c.get("status")))}</td><td>{_esc(c.get("result") or c.get("note") or "")}</td></tr>')
        parts.append('</tbody></table></details>')
    srcs = s.get("sources") or []
    if srcs:
        parts.append('<details><summary class="small">来源索引（' + str(len(srcs)) + '）</summary><ul class="small">')
        for x in srcs:
            parts.append(f'<li>来源编号：{_esc(x.get("id"))} · {_link(x.get("url"), x.get("id"), label=(x.get("title") or x.get("url") or "来源"))} <span class="muted">· {_esc(_publisher_zh(x.get("publisher")))} · {_esc(_source_type_zh(x.get("source_type")))} · 证据等级 {_esc(str(x.get("evidence_grade") or "").upper())}</span></li>')
        parts.append('</ul></details>')
    parts.append('</section>')
    return chr(10).join(parts)


def resolve_for_payload(payload: Any, fallback_query: str = "", *, explicit_dir: str | Path | None = None, explicit_aliases: str | Path | None = None) -> dict[str, Any] | None:
    """Find flagship evidence for a product API payload by trying its identifier strings."""
    seen: list[str] = []
    def walk(obj: Any, depth: int = 0) -> None:
        if depth > 5 or len(seen) >= 60: return
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, (str, int)):
                    sv = str(v).strip()
                    if sv and (re.search(r"\d{6,}|^[A-Z]\d{3,}|^[MKP]\d{5,}$", str(k), re.I) or re.search(r"^\d{8,14}$|^[MKP]\d{5,}(/S\d+)?$|^[A-Z]{1,5}-?\d{3,}[A-Z0-9-]*$", sv, re.I)):
                        seen.append(sv)
                walk(v, depth + 1)
        elif isinstance(obj, list):
            for v in obj[:50]: walk(v, depth + 1)
    walk(payload)
    if fallback_query: seen.insert(0, str(fallback_query))
    tried = set()
    for q in seen:
        if q in tried: continue
        tried.add(q)
        res = resolve_flagship(q, explicit_dir=explicit_dir, explicit_aliases=explicit_aliases)
        if isinstance(res, dict) and res.get("status") == "resolved":
            return res
    return None


def _origin_histogram(raw: dict[str, Any]) -> dict[str, int]:
    hist: dict[str, int] = {}
    for x in raw.get("sources") or []:
        if not isinstance(x, dict): continue
        o = str(x.get("origin") or x.get("source_origin") or "unknown")
        hist[o] = hist.get(o, 0) + 1
    return hist


def audit_flagship(explicit_dir: str | Path | None = None, explicit_aliases: str | Path | None = None) -> list[dict[str, Any]]:
    """Per-product integration audit: identity resolution, sources, provenance, uncertainties, readable sections."""
    out: list[dict[str, Any]] = []
    _dd = data_dir(explicit_dir)
    _pf = _load_json(_dd / "FLAGSHIP-002.portfolio-index-v1.json") if _dd else None
    _im = _load_json(_dd / "FLAGSHIP-002.real-product-images-v1.json") if _dd else None
    _pf_by_id = {str(r.get("product_id")): r for r in ((_pf or {}).get("rows") or []) if isinstance(r, dict)} if isinstance(_pf, dict) else {}
    _im_by_id = {str(r.get("product_id")): r for r in ((_im or {}).get("products") or []) if isinstance(r, dict)} if isinstance(_im, dict) else {}
    for p in _load_products(explicit_dir, explicit_aliases):
        raw = p["raw"]; ident = p["identity"]
        primary = ident.get("udi_di") or ident.get("ref") or ident.get("pma") or ident.get("brand") or p["title_zh"]
        res = resolve_flagship(str(primary), explicit_dir=explicit_dir, explicit_aliases=explicit_aliases)
        method = res.get("matched_by")
        if res.get("status") != "resolved":
            res = resolve_flagship(p["title_zh"], explicit_dir=explicit_dir, explicit_aliases=explicit_aliases)
            method = "title_zh_fallback"
        resolved = res.get("status") == "resolved" and res.get("slug") == p["slug"]
        sec = res.get("sections") if resolved else {}
        rp = sec.get("research_package") if isinstance(sec, dict) else None
        mi = sec.get("media_index") if isinstance(sec, dict) else None
        srcs = [x for x in ((raw.get("sources") or [])) if isinstance(x, dict)]
        sources_with_url = sum(1 for x in srcs if x.get("url"))
        fda_docs = sec.get("fda_documents") or [] if isinstance(sec, dict) else []
        traceable_docs = sum(1 for x in fda_docs if isinstance(x, dict) and x.get("url"))
        if isinstance(rp, dict):
            traceable_docs += sum(1 for x in (rp.get("fda_documents") or []) if isinstance(x, dict) and x.get("url"))
        origin_summary = raw.get("source_origin") if isinstance(raw.get("source_origin"), dict) else {}
        readable = sorted(k for k, v in (sec or {}).items() if v not in (None, "", [], {}) and k not in ("data_status", "coverage")) if resolved else []
        out.append({
            "slug": p["slug"], "product_id": p["product_id"], "title_zh": p["title_zh"], "title_en": p["title_en"],
            "primary_query": primary, "identity_resolved": bool(resolved), "resolution_method": method if resolved else None,
            "identity": ident,
            "sources_total": len(srcs), "sources_with_url": sources_with_url,
            "source_origin_histogram": _origin_histogram(raw),
            "source_origin_summary": {k: v for k, v in origin_summary.items() if k != "note"},
            "traceable_fda_documents": traceable_docs,
            "counts": (res.get("counts") if resolved else {}),
            "portfolio_conflicts": res.get("data_conflicts") if resolved else [],
            "has_research_package": bool(rp), "has_media_index": bool(mi),
            "research_package": {"schema": rp.get("schema"), "fda_documents": len(rp.get("fda_documents") or []),
                                 "engineering_verification": len(rp.get("engineering_verification") or []),
                                 "rd_questions": len(rp.get("rd_questions") or []),
                                 "boundaries": len(rp.get("boundaries") or [])} if isinstance(rp, dict) else None,
            "media_assets": mi.get("asset_count", 0) if isinstance(mi, dict) else 0,
            "uncertainties": {"data_status": raw.get("status"), "unknowns": len((res.get("sections") or {}).get("unknowns") or []) if resolved else len(raw.get("unknowns") or []),
                              "conflicts": len((res.get("sections") or {}).get("conflicts") or []) if resolved else len(raw.get("conflicts") or []),
                              "open_items": len(raw.get("open_items") or [])},
            "frontend_readable_sections": readable,
            "research_updated_at": raw.get("generated_at"),
            "portfolio_index": (lambda _r: {"priority_tier": _r.get("priority_tier"), "priority_order": _r.get("priority_order"),
                                             "publication_exists_zh": _r.get("publication_exists_zh"), "publication_exists_en": _r.get("publication_exists_en"),
                                             "metrics": _r.get("metrics") or {}})(_pf_by_id.get(str(p["product_id"])) or _pf_by_id.get(p["slug"]) or {}),
            "official_images": (lambda _r: {"status": _r.get("status"), "official_source_page": _r.get("official_source_page"),
                                             "asset_count": len(_r.get("assets") or []),
                                             "assets": [{"asset_id": _a.get("asset_id"), "local_path": _a.get("local_path"), "status": _a.get("status")} for _a in (_r.get("assets") or []) if isinstance(_a, dict)]})(_im_by_id.get(str(p["product_id"])) or _im_by_id.get(p["slug"]) or {}),
            "api": {"resolve": "/api/radar/flagship?query=" + quote(str(primary), safe=""),
                    "detail": "/api/radar/device?query=" + quote(str(primary), safe=""),
                    "page": "/flagship/farawave-31mm" if p["slug"] == "FARAWAVE-01" else "/flagship",
                    "legacy_product_api": "/api/devices/" + quote(str(primary), safe="")},
        })
    return out


def payload_etag(payload: Any) -> str:
    """Stable weak ETag for a JSON-serializable flagship payload (key order independent)."""
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")
    return 'W/"' + hashlib.sha256(raw).hexdigest()[:24] + '"'


def cache_headers(payload: Any, max_age: int = 60) -> dict[str, str]:
    return {"ETag": payload_etag(payload), "Cache-Control": f"public, max-age={int(max_age)}"}


__all__ = ["resolve_flagship", "resolve_for_payload", "list_products", "data_dir", "aliases_path", "render_flagship_html", "render_flagship_summary", "load_aliases", "audit_flagship", "payload_etag", "cache_headers", "SCHEMA", "SCHEMA_RESOLUTION"]
