"""Generic product identity resolution for FLAGSHIP-001 (Role 02).

Seeds are confirmed identity anchors kept separately from the algorithm. The resolver never guesses
between same-name variants: exact identifiers resolve; ambiguous names return candidates; explicit
size/negative constraints from the seed block a wrong target.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
SEEDS_DIR = ROOT / "config" / "flagship"
DEFAULT_REFERENCE_DB = os.environ.get("MEDRADAR_REFERENCE_DB") or "/srv/medradar/reference_slim.db"

IDENTIFIER_PATTERNS = {
    "udi_di": re.compile(r"^\d{12,14}$"),
    "pma": re.compile(r"^P\d{6}(?:/S\d+)?$", re.I),
    "k_number": re.compile(r"^K\d{6}$", re.I),
    "nct": re.compile(r"^NCT\d{8}$", re.I),
    "recall": re.compile(r"^Z-\d{4}-\d{4}$", re.I),
}
SIZE_RE = re.compile(r"(?<![A-Za-z0-9])(\d{1,2}(?:\.\d+)?)\s*mm(?![A-Za-z])", re.I)
TOKEN_RE = re.compile(r"[a-z0-9]+", re.I)
STOP = {"mm", "the", "and", "or", "of", "for", "with", "a", "an", "to", "in", "by"}


def load_seed(slug_or_path: str | os.PathLike[str]) -> dict[str, Any]:
    path = Path(slug_or_path)
    if not path.is_file():
        candidate = SEEDS_DIR / (str(slug_or_path) + ".json")
        if not candidate.is_file():
            candidate = SEEDS_DIR / (str(slug_or_path).lower() + ".json")
        path = candidate
    if not path.is_file():
        raise FileNotFoundError(f"flagship seed not found: {slug_or_path}")
    return json.loads(path.read_text(encoding="utf-8"))


def list_seeds() -> list[dict[str, Any]]:
    out = []
    for path in sorted(SEEDS_DIR.glob("*.json")):
        if path.name == "candidates.json": continue
        try:
            seed = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(seed, dict) or not seed.get("slug") or not seed.get("product_id"): continue
        out.append({"slug": seed.get("slug"), "product_id": seed.get("product_id"),
                    "title_zh": seed.get("title_zh"), "path": str(path)})
    return out


def _norm(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "").strip())


def _plain(value: Any) -> str:
    return _norm(value).casefold()


def _tokens(value: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(_plain(value)) if len(t) >= 2 and t not in STOP and not t.isdigit()]


def _prefix_bounds(text: str) -> tuple[str, str]:
    last = text[-1]
    return text, text[:-1] + chr(ord(last) + 1)


def _has_term(text: str, term: str) -> bool:
    t = _plain(text); n = _plain(term)
    if not n:
        return False
    if re.search(r"[^a-z0-9]", n):
        return n in t
    return bool(re.search(r"(?<![a-z0-9])" + re.escape(n) + r"(?![a-z0-9])", t))


def _db_rows(db_path: str | None, sql: str, params: tuple = ()) -> tuple[list[dict[str, Any]] | None, str | None]:
    if not db_path or not os.path.isfile(str(db_path)):
        return None, "reference_db_not_available"
    try:
        con = sqlite3.connect("file:" + str(db_path) + "?mode=ro", uri=True, timeout=10)
        con.row_factory = sqlite3.Row
        try:
            return [dict(r) for r in con.execute(sql, params).fetchall()], None
        finally:
            con.close()
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def _udi_candidate(row: dict[str, Any], seed: dict[str, Any], reason: str) -> dict[str, Any]:
    ident = seed.get("identity") or {}
    codes = row.get("product_codes")
    if isinstance(codes, str):
        try: codes = json.loads(codes)
        except ValueError: codes = [codes]
    di = str(row.get("di") or str(row.get("device_key") or "").replace("di:", ""))
    is_target = bool(str(di) == str(ident.get("udi_di") or "") or
                     (_plain(row.get("version_or_model")) and _plain(row.get("version_or_model")) == _plain(ident.get("ref"))))
    brand = _norm(row.get("brand_name"))
    variant_scope = "target" if is_target else ("nav_variant" if _has_term(brand, "NAV") else "other_variant")
    return {"candidate_id": f"variant:ref:{_norm(row.get('version_or_model')) or di}",
            "product_id": seed.get("product_id"), "is_seed_target": is_target,
            "udi_di": di, "ref": _norm(row.get("version_or_model") or row.get("catalog_number")),
            "brand_name": brand, "company_name": _norm(row.get("company_name")),
            "product_codes": codes if isinstance(codes, list) else [], "variant_scope": variant_scope,
            "match_method": reason, "source": "reference_db.udi_device"}


def resolve(query: str, seed: dict[str, Any] | None = None, reference_db: str | None = None) -> dict[str, Any]:
    q = _norm(query)
    result: dict[str, Any] = {"query": q, "status": "not_found", "selected": None, "candidates": [],
                              "anchors": [], "requires_disambiguation": False, "reason": "",
                              "seed": seed.get("slug") if seed else None,
                              "reference_db": reference_db if reference_db and os.path.isfile(str(reference_db)) else None}
    if not q:
        result["status"] = "incomplete"; result["reason"] = "empty query"; return result
    ident = (seed or {}).get("identity") or {}
    size_matches = SIZE_RE.findall(q)
    explicit_size = float(size_matches[0]) if size_matches else None
    target_size = ident.get("size_mm")
    seed_negative = [t for t in (seed or {}).get("negative_terms") or [] if _has_term(q, t)]
    seed_text = _plain(" ".join(str(v) for v in ident.values() if isinstance(v, (str, int, float))))
    for group in ((seed or {}).get("aliases") or {}).values():
        seed_text += " " + _plain(" ".join(group or []))
    query_tokens = _tokens(q)
    seed_alias_match = bool(query_tokens) and all(t in seed_text for t in query_tokens)
    size_conflict = bool(explicit_size is not None and target_size not in (None, "") and float(target_size) != explicit_size)
    can_target = bool(seed and not seed_negative and not size_conflict)
    db_available = bool(reference_db and os.path.isfile(str(reference_db)))
    anchors: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    db_error = None

    # Exact identifiers first. PMA/NCT/recall are anchors, not single-variant identities.
    upper = q.upper().split()[0] if q.split() else q.upper()
    if IDENTIFIER_PATTERNS["udi_di"].match(upper):
        rows, db_error = _db_rows(reference_db, "SELECT * FROM udi_device WHERE di = ? OR device_key = ? LIMIT 5", (upper, "di:" + upper))
        rows = rows or []
        candidates = [_udi_candidate(r, seed or {}, "udi_di_exact") for r in rows]
        if seed and can_target and upper == str(ident.get("udi_di") or ""):
            result.update({"status": "resolved", "selected": candidates[0] if candidates else {"candidate_id": f"variant:{seed.get('slug')}", "is_seed_target": True, "udi_di": upper, "ref": ident.get("ref"), "variant_scope": "target", "match_method": "seed_udi_di_exact", "source": "seed"},
                           "candidates": candidates or [result.get("selected")], "reason": "exact udi_di in seed"})
            return result
        result.update({"status": "ambiguous" if candidates else "not_found", "candidates": candidates,
                       "requires_disambiguation": bool(candidates), "reason": "UDI-DI exact lookup; no seed target match" if candidates else "UDI-DI not found"})
        return result
    if IDENTIFIER_PATTERNS["pma"].match(upper):
        pma = upper.split("/")[0]
        rows, db_error = _db_rows(reference_db, "SELECT * FROM pma_approval WHERE pma_number = ? LIMIT 100", (pma,))
        rows = rows or []
        anchors = [{"kind": "pma", "value": upper, "records": len(rows), "scope": "system", "match_method": "pma_exact"}]
        if seed and _norm(ident.get("pma")).upper() == pma:
            # PMA is system-level: return all family variants, never auto-select a size.
            brand = str(ident.get("brand") or "").split()[0]
            lo, hi = _prefix_bounds(brand)
            udi_rows, db_error = _db_rows(reference_db, "SELECT * FROM udi_device WHERE brand_name >= ? AND brand_name < ? LIMIT 50", (lo, hi))
            candidates = [_udi_candidate(r, seed, "pma_family_anchor") for r in (udi_rows or [])]
            result.update({"status": "ambiguous", "candidates": candidates, "anchors": anchors, "requires_disambiguation": True,
                           "reason": "PMA is a system/family-level anchor; choose the specific variant by REF/UDI"})
            return result
        result.update({"status": "ambiguous" if rows else "not_found", "anchors": anchors, "reason": "PMA lookup (system-level)"})
        return result
    if IDENTIFIER_PATTERNS["nct"].match(upper):
        rows, db_error = _db_rows(reference_db, "SELECT * FROM trial WHERE nct_id = ? LIMIT 5", (upper,))
        anchors = [{"kind": "trial", "value": upper, "found": bool(rows), "scope": "study", "match_method": "nct_exact"}]
        if seed and upper in [str(x).upper() for x in ident.get("clinical_trials") or []]:
            brand = str(ident.get("brand") or "").split()[0]
            lo, hi = _prefix_bounds(brand)
            udi_rows, db_error = _db_rows(reference_db, "SELECT * FROM udi_device WHERE brand_name >= ? AND brand_name < ? LIMIT 50", (lo, hi))
            candidates = [_udi_candidate(r, seed, "trial_anchor") for r in (udi_rows or [])]
            result.update({"status": "ambiguous", "candidates": candidates, "anchors": anchors, "requires_disambiguation": True,
                           "reason": "NCT is a study/root anchor; ADVENT/system evidence is not 31mm-specific"})
            return result
        result.update({"status": "ambiguous" if anchors else "not_found", "anchors": anchors, "reason": "trial lookup"})
        return result
    if IDENTIFIER_PATTERNS["recall"].match(upper):
        if seed and upper in [str(x).upper() for x in ident.get("recall_numbers") or []]:
            target = {"candidate_id": f"variant:{seed.get('slug')}", "is_seed_target": True,
                      "ref": ident.get("ref"), "udi_di": ident.get("udi_di"), "variant_scope": "target",
                      "match_method": "recall_seed_anchor", "source": "seed"}
            result.update({"status": "resolved", "selected": target, "candidates": [target], "anchors": [{"kind": "recall", "value": upper, "scope": "device", "target_ref": ident.get("ref")}], "reason": "recall number mapped in seed to target REF"})
            return result
        result["anchors"] = [{"kind": "recall", "value": upper}]; result["status"] = "not_found"; result["reason"] = "recall lookup not in seed"; return result
    if IDENTIFIER_PATTERNS["k_number"].match(upper):
        rows, db_error = _db_rows(reference_db, "SELECT * FROM udi_premarket WHERE submission_number = ? LIMIT 20", (upper,))
        rows = rows or []
        udi_rows = []
        for r in rows:
            got, _ = _db_rows(reference_db, "SELECT * FROM udi_device WHERE device_key = ? LIMIT 1", (r.get("device_key"),))
            udi_rows.extend(got or [])
        candidates = [_udi_candidate(r, seed or {}, "k_number_exact") for r in udi_rows]
        result.update({"status": "ambiguous" if len(candidates) > 1 else ("resolved" if candidates else "not_found"), "candidates": candidates,
                       "selected": candidates[0] if len(candidates) == 1 else None, "requires_disambiguation": len(candidates) > 1,
                       "reason": "K-number lookup"})
        return result

    # Exact REF / model tokens (single token without whitespace).
    if " " not in q and re.search(r"\d", q):
        rows, db_error = _db_rows(reference_db, "SELECT * FROM udi_device WHERE version_or_model = ? COLLATE NOCASE OR catalog_number = ? COLLATE NOCASE LIMIT 20", (q, q))
        rows = rows or []
        candidates = [_udi_candidate(r, seed or {}, "ref_or_model_exact") for r in rows]
        if seed and can_target and _plain(ident.get("ref")) == _plain(q):
            if candidates:
                selected = next((c for c in candidates if c.get("is_seed_target")), candidates[0])
                result.update({"status": "resolved", "selected": selected, "candidates": candidates, "reason": "exact REF in seed + UDI registry"})
            else:
                selected = {"candidate_id": f"variant:{seed.get('slug')}", "is_seed_target": True, "ref": ident.get("ref"), "udi_di": ident.get("udi_di"), "variant_scope": "target", "match_method": "ref_seed_exact", "source": "seed"}
                result.update({"status": "resolved", "selected": selected, "candidates": [selected], "reason": "exact REF in seed (reference DB row not supplied)"})
            return result
        if len(candidates) == 1:
            result.update({"status": "resolved", "selected": candidates[0], "candidates": candidates, "reason": "unique exact model/REF match"}); return result
        result.update({"status": "ambiguous" if candidates else "not_found", "candidates": candidates, "requires_disambiguation": len(candidates) > 1, "reason": "REF/model lookup"})
        return result

    # Name search: prefix query + token filter; seed can resolve only if size/negative constraints pass.
    search_word = _tokens(q)[0] if _tokens(q) else q
    if seed and _tokens(ident.get("brand") or "") and _tokens(ident.get("brand") or "")[0] in query_tokens:
        search_word = _tokens(ident.get("brand"))[0]
    bounds_text = search_word.upper() if search_word else search_word
    lo, hi = _prefix_bounds(bounds_text)
    rows, db_error = _db_rows(reference_db, "SELECT * FROM udi_device WHERE brand_name >= ? AND brand_name < ? LIMIT 100", (lo, hi))
    if not rows and search_word and search_word != bounds_text:
        lo2, hi2 = _prefix_bounds(search_word)
        rows, db_error = _db_rows(reference_db, "SELECT * FROM udi_device WHERE brand_name >= ? AND brand_name < ? LIMIT 100", (lo2, hi2))
    rows = rows or []
    want = _tokens(q)
    filtered = []
    for r in rows or []:
        blob = _plain(" ".join(str(r.get(k) or "") for k in ("brand_name", "company_name", "version_or_model", "catalog_number", "product_codes")))
        if all(tok in blob for tok in want):
            filtered.append(r)
    candidates = [_udi_candidate(r, seed or {}, "brand_name_prefix") for r in filtered]
    # seed synthetic candidate when DB unavailable or target row absent
    if seed and can_target and seed_alias_match:
        if not any(c.get("is_seed_target") for c in candidates):
            candidates.append({"candidate_id": f"variant:{seed.get('slug')}", "is_seed_target": True, "product_id": seed.get("product_id"),
                               "udi_di": ident.get("udi_di"), "ref": ident.get("ref"), "brand_name": ident.get("brand"),
                               "company_name": ident.get("company"), "variant_scope": "target", "match_method": "seed_alias", "source": "seed"})
    if seed:
        for v in seed.get("other_observed_variants") or []:
            refv = str(v.get("ref") or "")
            if refv and not any(str(c.get("ref") or "").upper() == refv.upper() for c in candidates):
                reasonv = str(v.get("reason") or "")
                is_nav = "NAV" in reasonv.upper() or "NAV" in str(v.get("brand") or "").upper()
                candidates.append({"candidate_id": "variant:ref:" + refv, "is_seed_target": False, "product_id": seed.get("product_id"),
                                   "udi_di": v.get("udi_di"), "ref": refv, "brand_name": v.get("brand") or "",
                                   "company_name": ident.get("company"), "variant_scope": "nav_variant" if is_nav else "other_variant",
                                   "match_method": "seed_other_variant", "source": "seed"})
    if seed and seed_alias_match and can_target:
        if explicit_size is not None and target_size is not None and float(target_size) == explicit_size:
            selected = next(c for c in candidates if c.get("is_seed_target"))
            result.update({"status": "resolved", "selected": selected, "candidates": candidates, "reason": "seed alias + explicit size constraint"})
            return result
        # Brand-only alias: ambiguous if DB has multiple rows or multiple variants exist.
        if len(candidates) <= 1 and not (seed.get("other_observed_variants")):
            selected = next((c for c in candidates if c.get("is_seed_target")), candidates[0] if candidates else None)
            result.update({"status": "resolved", "selected": selected, "candidates": candidates, "reason": "unique seed alias"})
            return result
        result.update({"status": "ambiguous", "candidates": candidates, "requires_disambiguation": True,
                       "reason": "same-name FARAWAVE family has multiple variants; choose by REF/UDI/31mm+exact constraints"})
        return result
    if candidates:
        if len(candidates) == 1 and not seed:
            result.update({"status": "resolved", "selected": candidates[0], "candidates": candidates, "reason": "unique brand-name match"})
        else:
            result.update({"status": "ambiguous", "candidates": candidates, "requires_disambiguation": True,
                           "reason": "multiple candidates or seed constraint mismatch; do not auto-select"})
        if seed_negative: result["reason"] += f" (negative term: {seed_negative[0]})"
        if size_conflict: result["reason"] += f" (explicit size {explicit_size}mm conflicts with target {target_size}mm)"
        return result
    result["status"] = "not_found"; result["reason"] = db_error or "no matching product candidate"
    return result


__all__ = ["load_seed", "list_seeds", "resolve", "SEEDS_DIR", "DEFAULT_REFERENCE_DB"]
