#!/usr/bin/env python3
"""Verify the Mindray ePM10 dossier and append every run."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v26.log"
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
    base = load("docs/data/flagship/13-MINDRAY-EPM10.json")
    package = load("docs/data/flagship/13-MINDRAY-EPM10.research-package-v1.json")
    media = load("docs/data/flagship/13-MINDRAY-EPM10.media-index.json")
    queue = load("research/phase-ii-agent02/research-queue-v1.json")
    portfolio = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_map = {s["id"]: s for s in sources}
    source_ids = [s["id"] for s in sources]
    claims = {p["claim_id"]: p for p in params}
    check("epm10_counts", len(sources) == 7 and len(params) == 12 and media["status"] == "no_verified_product_image_in_this_round", sources=len(sources), parameters=len(params))
    check("epm10_unique_ids_and_boundaries", len(source_ids) == len(set(source_ids)) and len(claims) == len(params) and len(package["boundaries"]) == len(set(package["boundaries"])))
    identity = base["identity"]
    check("epm10_exact_identity", identity["specific_model"] == "ePM 10" and identity["udi_di"] == "06936415927196" and identity["product_code"] == "MHX" and identity["mri_safety"] == "MR Unsafe")
    check("epm10_original_fda_and_version_chain", source_map["E02"]["type"] == "regulatory_original" and source_map["E03"]["type"] == "regulatory_original" and source_map["E07"]["type"] == "regulatory_record" and identity["paper_tested_configuration"]["software"] == "V2" and "ePM 10M" in base["regulatory"]["boundary"])
    paper_text = "\n".join(json.dumps(claims[f"MINDRAY-EPM10-C{n:03d}"], ensure_ascii=False) for n in range(4, 8))
    check("epm10_arrhythmia_results_and_limits", all(x in paper_text for x in ["0.15 mV", "5 s", "100 bpm", "6 PVCs", "44/57", "77.2%", "324", "205", "1.58", "VT 36", "VF/VT 106", "NSVT 173", "AVR 0", "GE资助", "同步ECG回放", "iPM12"]))
    check("epm10_current_family_boundary", claims["MINDRAY-EPM10-C009"]["evidence_grade"] == "C" and "当前家族参数不能套到V2" in claims["MINDRAY-EPM10-C009"]["chinese_explanation"])
    check("epm10_maude_negative_boundary", base["postmarket"]["maude"]["result"] == "no matches in executed exact-brand query; not proof of absence" and "不能用来宣称V2无召回或无不良事件" in claims["MINDRAY-EPM10-C010"]["chinese_explanation"])

    unresolved = []
    for node in walk(package):
        refs = list(node.get("source_ids", [])) if isinstance(node.get("source_ids"), list) else []
        if isinstance(node.get("primary_source_id"), str):
            refs.append(node["primary_source_id"])
        unresolved.extend(x for x in refs if isinstance(x, str) and x not in source_ids)
    check("epm10_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/13-MINDRAY-EPM10.json", "docs/data/flagship/13-MINDRAY-EPM10.json")
    check("epm10_structural_gate", report is not None and not report.fails and not error, fails=report.fails if report else [])

    candidate = next(x for x in queue["paper_linked_new_product_candidates"] if x["product"] == "Mindray ePM10")
    product = next(x for x in portfolio["products"] if x["file"] == "13-MINDRAY-EPM10.json")
    check("epm10_queue_and_portfolio", candidate["status"] == "verified_new_dossier" and product["sources"] == 7 and product["key_parameters"] == 12 and product["direct_model_papers"] == 1 and product["live"]["deployment"] == "not_deployed" and portfolio["summary"]["main_product_dossiers"] == 13)
    doc_text = "\n".join((ROOT / f"docs/flagship-001/13-MINDRAY-EPM10/{name}").read_text(encoding="utf-8") for name in ["README.md", "publication-v1-zh.md", "deep-read-20min.md"])
    check("epm10_chinese_docs_current", all(x in doc_text for x in ["7 条来源", "12 项关键参数", "V2", "44/57", "1.58", "无匹配"]))

    targets = [ROOT / "docs/data/flagship/13-MINDRAY-EPM10.json", ROOT / "docs/data/flagship/13-MINDRAY-EPM10.research-package-v1.json", ROOT / "docs/data/flagship/13-MINDRAY-EPM10.media-index.json"]
    before = [p.read_bytes() for p in targets]
    run = subprocess.run([sys.executable, str(ROOT / "research/phase-ii-agent02/build_mindray_epm10.py")], cwd=ROOT, capture_output=True, text=True)
    after = [p.read_bytes() for p in targets]
    check("epm10_build_idempotent", run.returncode == 0 and before == after, exit_code=run.returncode, stderr=run.stderr[-500:])

    trajectory = load("research/phase-ii-agent02/test-trajectory.json")
    current = next((r for r in trajectory["runs"] if r["command"] == "current worktree with Mindray ePM10 new dossier: all 15 flagship test files"), None)
    baseline = next((r for r in trajectory["runs"] if r["command"] == "controlled baseline excluding Mindray ePM10 increment"), None)
    current_values = tuple(current[k] for k in ["collected", "passed", "skipped", "failed"]) if current else None
    baseline_values = tuple(baseline[k] for k in ["collected", "passed", "skipped", "failed"]) if baseline else None
    check("epm10_controlled_regression", current_values == (223, 205, 8, 18) and baseline_values == (223, 205, 8, 18) and trajectory["epm10_increment_followup"]["new_failure_nodes"] == [], current=current_values, baseline=baseline_values)
    check("epm10_nonclaims", all(x in package["phase-ii-agent02_upgrade"]["not_claimed"] for x in ["生产部署", "ePM10临床性能已由论文证明", "V2原始IFU已取得", "MAUDE无匹配即无事件"]))
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v26/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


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
