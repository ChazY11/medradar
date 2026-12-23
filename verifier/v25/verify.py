#!/usr/bin/env python3
"""Verify the Philips MX430 dossier and append every run."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v25.log"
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
    base = load("docs/data/flagship/12-PHILIPS-MX430.json")
    package = load("docs/data/flagship/12-PHILIPS-MX430.research-package-v1.json")
    media = load("docs/data/flagship/12-PHILIPS-MX430.media-index.json")
    queue = load("research/phase-ii-agent02/research-queue-v1.json")
    portfolio = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_map = {s["id"]: s for s in sources}
    source_ids = [s["id"] for s in sources]
    claims = {p["claim_id"]: p for p in params}
    check("mx430_counts", len(sources) == 8 and len(params) == 16 and media["status"] == "no_verified_product_image_in_this_round", sources=len(sources), parameters=len(params))
    check("mx430_unique_ids_and_boundaries", len(source_ids) == len(set(source_ids)) and len(claims) == len(params) and len(package["boundaries"]) == len(set(package["boundaries"])))
    identity = base["identity"]
    check("mx430_exact_identity", identity["specific_model"] == "866061" and identity["udi_di"] == "00884838057562" and identity["product_code"] == "MWI" and "K090785" in base["regulatory"]["boundary"])
    check("mx430_regulatory_version_boundaries", claims["PHILIPS-MX430-C002"]["page_number"] == 103 and "不自动推荐或自动修改限值" in claims["PHILIPS-MX430-C002"]["value"] and source_map["P03"]["type"] == "regulatory_original" and "M.04.00-149" in identity["paper_tested_configuration"]["software"])
    paper_text = "\n".join(json.dumps(claims[f"PHILIPS-MX430-C{n:03d}"], ensure_ascii=False) for n in range(5, 9))
    check("mx430_arrhythmia_results_and_limits", all(x in paper_text for x in ["0.15 mV", "最大4 s", "100 bpm", "6 PVCs", "43/57", "75.4%", "304", "205", "1.48", "NSVT 117", "AVR 180", "GE资助", "同步ECG回放", "MX850"]))
    nibp_text = "\n".join(json.dumps(claims[f"PHILIPS-MX430-C{n:03d}"], ensure_ascii=False) for n in range(9, 12))
    check("mx430_nibp_results_and_limits", all(x in nibp_text for x in ["48.88", "50.56", "30 mmHg", "240 bpm", "未评价准确性", "一台", "GE资助", "未评价准确性"]))
    check("mx430_third_party_spec_grade", claims["PHILIPS-MX430-C004"]["evidence_grade"] == "D" and claims["PHILIPS-MX430-C015"]["evidence_grade"] == "D" and "不是Philips原始IFU" in claims["PHILIPS-MX430-C004"]["chinese_explanation"])
    recall = base["postmarket"]["recalls"][0]
    check("mx430_recall_boundary", recall["number"] == "Z-3249-2024" and recall["quantity"] == 545 and recall["fda_cause"] == "Nonconforming Material/Component" and "2024-04-26" in recall["scope"] and "非所有M.04设备" in recall["scope"])
    check("mx430_maude_boundary", base["postmarket"]["maude"]["total"] == 23 and "iv2-flex" in base["postmarket"]["maude"]["case"]["topic"] and "no patient adverse event" in base["postmarket"]["maude"]["case"]["topic"] and "不是故障率" in base["postmarket"]["maude"]["caveat"])

    unresolved = []
    for node in walk(package):
        refs = list(node.get("source_ids", [])) if isinstance(node.get("source_ids"), list) else []
        if isinstance(node.get("primary_source_id"), str):
            refs.append(node["primary_source_id"])
        unresolved.extend(x for x in refs if isinstance(x, str) and x not in source_ids)
    check("mx430_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/12-PHILIPS-MX430.json", "docs/data/flagship/12-PHILIPS-MX430.json")
    check("mx430_structural_gate", report is not None and not report.fails and not error, fails=report.fails if report else [])

    candidate = next(x for x in queue["paper_linked_new_product_candidates"] if x["product"] == "Philips IntelliVue MX430")
    product = next(x for x in portfolio["products"] if x["file"] == "12-PHILIPS-MX430.json")
    check("mx430_queue_and_portfolio", candidate["status"] == "verified_new_dossier" and product["sources"] == 8 and product["key_parameters"] == 16 and product["direct_model_papers"] == 2 and product["live"]["deployment"] == "not_deployed" and portfolio["summary"]["main_product_dossiers"] == 12)
    doc_text = "\n".join((ROOT / f"docs/flagship-001/12-PHILIPS-MX430/{name}").read_text(encoding="utf-8") for name in ["README.md", "publication-v1-zh.md", "deep-read-20min.md"])
    check("mx430_chinese_docs_current", all(x in doc_text for x in ["8 条来源", "16 项关键参数", "M.04.00-149", "43/57", "48.88", "Z-3249-2024"]))

    targets = [ROOT / "docs/data/flagship/12-PHILIPS-MX430.json", ROOT / "docs/data/flagship/12-PHILIPS-MX430.research-package-v1.json", ROOT / "docs/data/flagship/12-PHILIPS-MX430.media-index.json"]
    before = [p.read_bytes() for p in targets]
    run = subprocess.run([sys.executable, str(ROOT / "research/phase-ii-agent02/build_philips_mx430.py")], cwd=ROOT, capture_output=True, text=True)
    after = [p.read_bytes() for p in targets]
    check("mx430_build_idempotent", run.returncode == 0 and before == after, exit_code=run.returncode, stderr=run.stderr[-500:])

    trajectory = load("research/phase-ii-agent02/test-trajectory.json")
    current = next((r for r in trajectory["runs"] if r["command"] == "current worktree with Philips MX430 new dossier: all 15 flagship test files"), None)
    baseline = next((r for r in trajectory["runs"] if r["command"] == "controlled baseline excluding Philips MX430 increment"), None)
    current_values = tuple(current[k] for k in ["collected", "passed", "skipped", "failed"]) if current else None
    baseline_values = tuple(baseline[k] for k in ["collected", "passed", "skipped", "failed"]) if baseline else None
    check("mx430_controlled_regression", current_values == (223, 205, 8, 18) and baseline_values == (223, 205, 8, 18) and trajectory["mx430_increment_followup"]["new_failure_nodes"] == [], current=current_values, baseline=baseline_values)
    check("mx430_nonclaims", all(x in package["phase-ii-agent02_upgrade"]["not_claimed"] for x in ["生产部署", "MX430临床性能已由论文证明", "M.04.00-149原始IFU已取得", "召回覆盖所有M.04设备"]))
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v25/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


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
