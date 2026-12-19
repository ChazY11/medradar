"""Offline benchmark for flagship products (temp outputs; does not modify committed artifacts)."""
from __future__ import annotations

import json
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .pipeline import refresh


def benchmark_products(products: list[str], iterations: int = 1) -> dict[str, Any]:
    results = []
    for product in products:
        runs = []
        for _ in range(max(1, iterations)):
            with tempfile.TemporaryDirectory(prefix="flagship-bench-") as td:
                out = Path(td) / "contract.json"; state = Path(td) / "run.json"
                t0 = time.perf_counter()
                rep = refresh(product, reference_db="", out_path=str(out), state_path=str(state), force=True)
                ms = round((time.perf_counter() - t0) * 1000, 2)
                contract = json.loads(out.read_text(encoding="utf-8")) if out.is_file() else {}
                runs.append({"elapsed_ms": ms, "status": rep.get("status"), "verify_passed": bool((rep.get("verify") or {}).get("passed")),
                             "contract_bytes": out.stat().st_size if out.is_file() else 0,
                             "counts": (contract.get("quality_summary") or {}).get("counts") or {},
                             "coverage_status": (contract.get("quality_summary") or {}).get("coverage_status") or {}})
        results.append({"product": product, "iterations": max(1, iterations), "runs": runs,
                        "avg_ms": round(sum(r["elapsed_ms"] for r in runs) / len(runs), 2),
                        "max_ms": max(r["elapsed_ms"] for r in runs)})
    return {"schema": "flagship-001.bench.v1", "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00","Z"), "results": results}


__all__ = ["benchmark_products"]
