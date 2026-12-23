#!/usr/bin/env python3
"""Verify the GE B125M dossier and append every run."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v24.log"
CHECKS: list[dict] = []


def check(name: str, ok: bool, **values) -> None:
    row = {"name": name, "ok": bool(ok), **values}
    CHECKS.append(row)
    print(("PASS" if ok else "FAIL") + " " + name + " " + json.dumps(values, ensure_ascii=False, sort_keys=True))


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def walk(node):
    if isinstance(node, dict):
        yield node
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


def main() -> int:
    base = load("docs/data/flagship/11-GE-B125M.json")
    package = load("docs/data/flagship/11-GE-B125M.research-package-v1.json")
    media = load("docs/data/flagship/11-GE-B125M.media-index.json")
    queue = load("research/phase-ii-agent02/research-queue-v1.json")
    portfolio = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_map = {s["id"]: s for s in sources}
    source_ids = [s["id"] for s in sources]
    claims = {p["claim_id"]: p for p in params}
    check("b125m_counts", len(sources) == 8 and len(params) == 15 and media["status"] == "no_verified_product_image_in_this_round", sources=len(sources), parameters=len(params))
    check("b125m_unique_ids_and_boundaries", len(source_ids) == len(set(source_ids)) and len(claims) == len(params) and len(package["boundaries"]) == len(set(package["boundaries"])))
    identity = base["identity"]
    check("b125m_current_us_identity", identity["specific_model"] == "B125M VSP4 ATO MODEL" and identity["catalog_number"] == "6160000-104" and identity["udi_di"] == "00195278490247" and identity["pma_510k"] == "K242562" and identity["mri_safety"] == "MR Unsafe")
    check("b125m_original_fda_records", source_map["G02"]["type"] == "regulatory_original" and source_map["G03"]["type"] == "regulatory_original" and claims["GE-B125M-C002"]["page_number"] == 5 and claims["GE-B125M-C003"]["page_number"] == 6)
    check("b125m_paper_version_boundary", identity["paper_tested_configuration"]["software"] == "EK-Pro v14 / VSP 3.0" and "not available in the U.S. and not 510(k) cleared" in identity["paper_tested_configuration"]["us_availability"] and claims["GE-B125M-C004"]["status"] == "exact-model bench configuration")
    paper_text = "\n".join(json.dumps(claims[f"GE-B125M-C{n:03d}"], ensure_ascii=False) for n in range(4, 9))
    check("b125m_bench_results_and_limits", all(x in paper_text for x in ["56/57", "98.2%", "20", "0.10", "0.3 mV", "5 s", "100 bpm", "6 PVCs", "GE资助", "同步ECG回放", "临床结局"]))
    physical_text = "\n".join(json.dumps(claims[f"GE-B125M-C{n:03d}"], ensure_ascii=False) for n in range(9, 14))
    check("b125m_physical_module_environment", all(x in physical_text for x in ["280×312×175 mm", "≤4.2 kg", "IP22", "≤150 VA", ">4 h", "e-modules", "12波形", "5–40°C", "−20–60°C", "5–35°C", "−20–70°C"]))
    recall = base["postmarket"]["recalls"][0]
    check("b125m_recall_boundary", recall["number"] == "Z-0455-2026" and recall["quantity"] == 7408 and recall["fda_cause"] == "Component change control" and "不自动等同VSP 3.0论文设备" in recall["scope"])
    check("b125m_maude_boundary", base["postmarket"]["maude"]["total"] == 1 and "root could not be determined" in claims["GE-B125M-C015"]["original_excerpt"] and "不是故障率" in claims["GE-B125M-C015"]["chinese_explanation"])

    unresolved = []
    for node in walk(package):
        refs = list(node.get("source_ids", [])) if isinstance(node.get("source_ids"), list) else []
        if isinstance(node.get("primary_source_id"), str):
            refs.append(node["primary_source_id"])
        unresolved.extend(x for x in refs if isinstance(x, str) and x not in source_ids)
    check("b125m_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/11-GE-B125M.json", "docs/data/flagship/11-GE-B125M.json")
    check("b125m_structural_gate", report is not None and not report.fails and not error, fails=report.fails if report else [])

    candidate = next(x for x in queue["paper_linked_new_product_candidates"] if x["product"] == "GE HealthCare B125M")
    product = next(x for x in portfolio["products"] if x["file"] == "11-GE-B125M.json")
    check("b125m_queue_and_portfolio", candidate["status"] == "verified_new_dossier" and product["sources"] == 8 and product["key_parameters"] == 15 and product["direct_model_papers"] == 1 and product["live"]["deployment"] == "not_deployed" and portfolio["summary"]["main_product_dossiers"] == 11)
    doc_text = "\n".join((ROOT / f"docs/flagship-001/11-GE-B125M/{name}").read_text(encoding="utf-8") for name in ["README.md", "publication-v1-zh.md", "deep-read-20min.md"])
    check("b125m_chinese_docs_current", all(x in doc_text for x in ["8 条来源", "15 项关键参数", "VSP4 ATO", "VSP 3.0", "56/57", "7,408"]))

    targets = [ROOT / "docs/data/flagship/11-GE-B125M.json", ROOT / "docs/data/flagship/11-GE-B125M.research-package-v1.json", ROOT / "docs/data/flagship/11-GE-B125M.media-index.json"]
    before = [p.read_bytes() for p in targets]
    run = subprocess.run([sys.executable, str(ROOT / "research/phase-ii-agent02/build_ge_b125m.py")], cwd=ROOT, capture_output=True, text=True)
    after = [p.read_bytes() for p in targets]
    check("b125m_build_idempotent", run.returncode == 0 and before == after, exit_code=run.returncode, stderr=run.stderr[-500:])

    trajectory = load("research/phase-ii-agent02/test-trajectory.json")
    current = next((r for r in trajectory["runs"] if r["command"] == "current worktree with GE B125M new dossier: all 15 flagship test files"), None)
    baseline = next((r for r in trajectory["runs"] if r["command"] == "controlled baseline excluding GE B125M increment"), None)
    current_values = tuple(current[k] for k in ["collected", "passed", "skipped", "failed"]) if current else None
    baseline_values = tuple(baseline[k] for k in ["collected", "passed", "skipped", "failed"]) if baseline else None
    allowed = {"tests.test_flagship_evidence::test_audit_includes_portfolio_and_image_registry", "tests.test_flagship_evidence::test_product_audit_covers_ten_products", "tests.test_flagship_evidence::test_products_index_is_frontend_ready"}
    check("b125m_controlled_regression", current_values == (223, 205, 8, 18) and baseline_values == (223, 200, 8, 15) and set(trajectory["b125m_increment_followup"]["new_failure_nodes"]) == allowed, current=current_values, baseline=baseline_values)
    check("b125m_nonclaims", all(x in package["phase-ii-agent02_upgrade"]["not_claimed"] for x in ["生产部署", "VSP4临床性能已由论文证明", "VSP 3.0美国获批", "召回覆盖论文设备"]))
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v24/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        code = main()
        append_run(code)
        raise SystemExit(code)
    except SystemExit:
        raise
    except Exception as exc:
        check("unhandled_exception", False, error=f"{type(exc).__name__}: {exc}")
        append_run(2, f"{type(exc).__name__}: {exc}")
        raise SystemExit(2)
