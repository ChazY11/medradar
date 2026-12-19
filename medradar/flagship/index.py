"""Multi-product flagship index builder."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _load(path: Path) -> Any:
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError): return None


def build_index(contracts_dir: str | Path, candidates_path: str | Path | None = None, generated_at: str | None = None, seeds_dir: str | Path | None = None) -> dict[str, Any]:
    cdir = Path(contracts_dir)
    products = []
    for path in sorted(cdir.glob("*.contract-v1.json")):
        c = _load(path)
        if not isinstance(c, dict): continue
        slug = str(c.get("slug") or path.name.replace(".contract-v1.json", ""))
        run = _load(cdir / "runs" / f"{slug}.run.json") or {}
        q = c.get("quality_summary") or {}
        verify = run.get("verify") or {}
        products.append({
            "product_id": c.get("product_id"), "slug": slug, "title_zh": c.get("title_zh"), "title_en": c.get("title_en"),
            "contract_version": c.get("contract_version"), "generated_at": c.get("generated_at"),
            "identity": {k: (c.get("identity") or {}).get(k) for k in ("target_variant_id", "ref", "udi_di", "pma", "product_code")},
            "verify": {"passed": bool(verify.get("passed")), "checks_passed": verify.get("checks_passed"), "checks_total": verify.get("checks_total")},
            "counts": q.get("counts") or {}, "coverage_status": q.get("coverage_status") or {},
            "auto_sourced_ratio": (q.get("claims") or {}).get("auto_sourced_ratio"),
            "data_quality": q.get("data_quality") or {}, "gaps": q.get("gaps") or {},
            "content_hash": (run.get("content_hash") or (verify.get("content_hash"))),
            "artifact": path.name,
        })
    candidates = []
    cfg = _load(Path(candidates_path)) if candidates_path else None
    if isinstance(cfg, dict):
        for c in cfg.get("candidates") or []:
            candidates.append({"number": c.get("number"), "slug": c.get("slug"), "name": c.get("name"), "manufacturer": c.get("manufacturer"),
                               "status": c.get("status"), "target_ready_for_seed": c.get("target_ready_for_seed"), "anchors": c.get("anchors") or {}})
    seeds = []
    if seeds_dir:
        for sp in sorted(Path(seeds_dir).glob("*.json")):
            if sp.name == "candidates.json": continue
            sd = _load(sp)
            if not isinstance(sd, dict) or not sd.get("slug"): continue
            ident = sd.get("identity") or {}
            seeds.append({"slug": sd.get("slug"), "product_id": sd.get("product_id"), "title_zh": sd.get("title_zh"),
                          "ref": ident.get("ref"), "udi_di": ident.get("udi_di"), "pma": ident.get("pma"),
                          "seed_version": sd.get("seed_version"), "confirmation": sd.get("confirmation")})
    return {"schema": "flagship-001.index.v1", "generated_at": generated_at or datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"),
            "products": products, "candidates": candidates, "seeds": seeds,
            "summary": {"products": len(products), "verified_products": sum(1 for p in products if p["verify"]["passed"]),
                        "candidates": len(candidates), "candidates_ready_for_seed": sum(1 for c in candidates if c.get("target_ready_for_seed")), "seeds": len(seeds)}}


__all__ = ["build_index"]
