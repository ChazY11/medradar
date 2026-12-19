"""Draft seed generation and explicit human promotion for verified candidate anchors."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .candidates import default_candidates_path, load_candidates


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def draft_seed_from_candidate(c: dict[str, Any]) -> dict[str, Any]:
    anchors = c.get("anchors") or {}
    slug = str(c.get("slug") or "").upper()
    num = str(c.get("number") or "00")
    brand = str(anchors.get("brand_name") or c.get("name") or "").strip()
    manufacturer = str(c.get("manufacturer") or "").strip()
    ident: dict[str, Any] = {"manufacturer": manufacturer, "company": manufacturer, "brand": brand,
                             "family": c.get("name"), "product": c.get("name"), "variant_label": brand,
                             "ref": anchors.get("ref"), "udi_di": anchors.get("udi_di"), "pma": anchors.get("pma"),
                             "product_code": (anchors.get("product_codes") or [anchors.get("product_code")])[0] if (anchors.get("product_codes") or anchors.get("product_code")) else None,
                             "recall_numbers": [], "clinical_trials": [], "system": anchors.get("system_model")}
    if anchors.get("model"):
        ident["variant_label"] = str(anchors.get("model"))
    req_ids = {}
    if ident.get("ref"): req_ids["ref"] = ident["ref"]
    if ident.get("udi_di"): req_ids["udi_di"] = ident["udi_di"]
    if ident.get("pma"): req_ids["pma"] = ident["pma"]
    if ident.get("product_code"): req_ids["product_code"] = ident["product_code"]
    other = []
    for v in c.get("observed_variants") or []:
        if v.get("di") and str(v.get("di")) != str(ident.get("udi_di")):
            other.append({"ref": v.get("ref") or v.get("model"), "udi_di": v.get("di"), "reason": "observed other variant; do not merge with target"})
    return {"seed_version": "flagship-001.seed.draft.v1", "slug": slug, "product_id": f"FLAGSHIP-001-{num}",
            "title_zh": c.get("name"), "title_en": c.get("name"),
            "aliases": {"zh": [], "en": [c.get("name"), brand]},
            "identity": ident, "negative_terms": [],
            "other_observed_variants": other,
            "acceptance": {"required_identifiers": req_ids, "forbidden_target_variant_terms": [], "required_trials": [], "required_recalls": [],
                           "required_relations": ["variant_of", "belongs_to_family", "manufactured_by"], "system_scope_predicates": [], "candidate_patent_predicate": "candidate_patent", "min_claims": 1, "required_spec_units": False},
            "regulatory_anchor": c.get("official_regulatory_anchor") or {}, "regulatory_anchor_status": c.get("official_status"),
            "dossier_path": c.get("structured_data_path") or c.get("dossier_path"), "dossier_readme": c.get("dossier_path"),
            "confirmation": {"status": "draft_pending_industry_confirmation", "generated_at": _now(), "note": "Automated anchors only; do not promote without industry confirmation."},
            "sources": [c.get("evidence_file")] if c.get("evidence_file") else [], "notes": (c.get("gaps") or [""])[0] if c.get("gaps") else ""}


def write_draft_seeds(candidates_path: str | None = None, out_dir: str = "config/flagship/drafts") -> dict[str, Any]:
    cfg = load_candidates(candidates_path or default_candidates_path())
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    written = []
    for c in cfg.get("candidates") or []:
        if not c.get("target_ready_for_seed"): continue
        seed = draft_seed_from_candidate(c)
        path = out / (str(seed.get("slug") or c.get("slug")) + ".json")
        path.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        written.append(str(path))
    return {"written": written, "count": len(written)}


def promote_seed(slug: str, *, draft_dir: str = "config/flagship/drafts", seeds_dir: str = "config/flagship", confirm: bool = False, reviewer: str = "", overwrite: bool = False) -> dict[str, Any]:
    draft_path = Path(draft_dir) / (slug + ".json")
    if not confirm or not str(reviewer or "").strip():
        return {"status": "refused", "reason": "explicit --confirm and --by reviewer are required for industry confirmation"}
    if not draft_path.is_file():
        return {"status": "not_found", "reason": f"draft not found: {draft_path}"}
    seed = json.loads(draft_path.read_text(encoding="utf-8"))
    confirm_block = seed.get("confirmation") or {}
    if confirm_block.get("status") != "draft_pending_industry_confirmation":
        return {"status": "refused", "reason": "draft is not in pending confirmation state"}
    seed["seed_version"] = "flagship-001.seed.v1"
    seed["confirmation"] = {"status": "industry_confirmed", "confirmed_by": reviewer.strip(), "confirmed_at": _now()}
    out = Path(seeds_dir) / (str(seed.get("slug") or slug) + ".json")
    if out.exists() and not overwrite:
        return {"status": "refused", "reason": f"target seed exists: {out}; use overwrite only after review"}
    out.write_text(json.dumps(seed, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "promoted", "seed": str(out), "slug": seed.get("slug"), "confirmed_by": seed["confirmation"]["confirmed_by"]}


__all__ = ["draft_seed_from_candidate", "write_draft_seeds", "promote_seed"]
