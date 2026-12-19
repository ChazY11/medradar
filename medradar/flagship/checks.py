"""Cross-product seed/contract quality gate."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .contract import verify_contract
from .identity import list_seeds, load_seed
from .pipeline import default_paths
from .seeds import validate_seed


def run_checks(products: list[str] | None = None) -> dict[str, Any]:
    available = list_seeds()
    if products:
        wanted = set(products)
        available = [s for s in available if s.get("slug") in wanted]
    results = []
    for item in available:
        slug = str(item.get("slug"))
        try:
            seed = load_seed(slug)
        except Exception as exc:
            results.append({"slug": slug, "ok": False, "error": f"seed load failed: {exc}"}); continue
        sv = validate_seed(seed)
        paths = default_paths(slug, seed)
        out = paths.get("out"); artifact = __import__("pathlib").Path(str(out)) if out else None
        row: dict[str, Any] = {"slug": slug, "product_id": seed.get("product_id"), "seed_valid": sv.get("ok"), "seed_errors": sv.get("errors") or [], "artifact": str(out) if out else None}
        if not artifact or not artifact.is_file():
            row.update({"artifact_exists": False, "ok": False, "verify": None}); results.append(row); continue
        try:
            contract = __import__("json").loads(artifact.read_text(encoding="utf-8"))
            verify = verify_contract(contract, seed)
            row.update({"artifact_exists": True, "verify_passed": verify.get("passed"), "checks_passed": verify.get("checks_passed"), "checks_total": verify.get("checks_total"),
                        "failed_checks": [c for c in verify.get("checks") or [] if not c.get("passed")], "counts": verify.get("validation", {}).get("counts")})
        except Exception as exc:
            row.update({"artifact_exists": True, "verify_passed": False, "error": str(exc)})
        row["ok"] = bool(row.get("seed_valid") and row.get("verify_passed"))
        results.append(row)
    return {"schema": "flagship-001.check.v1", "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"),
            "ok": bool(results) and all(r.get("ok") for r in results), "count": len(results), "results": results}


__all__ = ["run_checks"]
