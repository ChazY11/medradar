#!/usr/bin/env python3
"""Verify the Micra AV2 research increment and append every run."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v22.log"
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
    base = load("docs/data/flagship/02-MICRA-AV2.json")
    package = load("docs/data/flagship/02-MICRA-AV2.research-package-v1.json")
    queue = load("research/phase-ii-agent02/research-queue-v1.json")
    portfolio = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_map = {s["id"]: s for s in sources}
    source_ids = [s["id"] for s in sources]
    claims = {p["claim_id"]: p for p in params}
    check("micra_counts", len(sources) == 21 and len(params) == 18, sources=len(sources), parameters=len(params))
    check("micra_unique_ids_and_boundaries", len(source_ids) == len(set(source_ids)) and len(claims) == len(params) and len(package["boundaries"]) == len(set(package["boundaries"])))
    check("micra_exact_identity", base["identity"]["specific_model"] == "MC2AVR1" and base["identity"]["udi_di"] == "00763000078645" and base["identity"]["pma"] == "P150033" and base["identity"]["key_supplement"].startswith("S161"))

    pma = base["regulatory"].get("original_web_record", {})
    m18 = source_map.get("M18", {})
    check("micra_s161_original_web_scope", pma.get("source_id") == "M18" and pma.get("date_received") == "2022-11-04" and pma.get("decision_date") == "2023-04-20" and pma.get("combination_product") is True and m18.get("type") == "pma_original_web_record" and "不是S161批准信或SSED" in m18.get("note", ""))
    label = json.dumps(base.get("indications_full_web", {}), ensure_ascii=False) + json.dumps(claims.get("MICRA-AV2-C011", {}), ensure_ascii=False)
    check("micra_full_label_and_sheath_boundary", all(x in label for x in ["VDD", "VVIR", "right ventricle", "23 Fr", "12.5 cm"]) and "不是AV2本体外径" in claims["MICRA-AV2-C011"]["chinese_explanation"])

    algorithm_text = "\n".join(json.dumps(claims[f"MICRA-AV2-C{n:03d}"], ensure_ascii=False) for n in range(13, 17))
    check("micra_four_algorithm_changes", all(x in algorithm_text for x in ["Auto+ A3", "40–70 bpm", "50 bpm", "Auto PVAB", "135 bpm", "425 ms", "90 bpm", ">50%"]))
    clinical_text = json.dumps(package["clinical_evidence"], ensure_ascii=False)
    check("micra_vendor_unpublished_not_clinical_superiority", "unpublished data" in algorithm_text and "no new clinical data" in clinical_text and package["clinical_evidence"]["algorithm_claims"]["clinical_superiority_established"] is False and "AV2算法临床优效" in package["phase-ii-agent02_upgrade"]["not_claimed"])
    check("micra_legacy_consensus_isolated", source_map["M21"]["type"] == "legacy_model_expert_consensus" and package["clinical_evidence"]["legacy_programming_consensus"]["model"] == "MC1AVR1" and package["clinical_evidence"]["legacy_programming_consensus"]["av2_discussed_by_panel"] is False and "not AV2 guidance" in claims["MICRA-AV2-C018"]["status"])

    pubs = package["publications"]
    av2_text = package["clinical_evidence"]["av2_specific"]
    check("micra_publication_taxonomy", len(pubs["direct"]) == 6 and len(pubs["background"]) == 1 and pubs["background"][0]["source_ids"] == ["M21"] and "No completed AV2-specific large randomized trial" in av2_text and "Do not attribute legacy P150033B outcomes to AV2" in av2_text)
    doc_text = "\n".join((ROOT / f"docs/flagship-001/02-MICRA-AV2/{name}").read_text(encoding="utf-8") for name in ["README.md", "publication-v1-zh.md", "deep-read-20min.md", "clinical-evidence-status.md", "ifu-specs.md"])
    check("micra_chinese_docs_current", "目前无 AV2 专属已发表临床" not in doc_text and "本轮未找到可核实的 AV2 专属已发表临床研究" not in doc_text and all(x in doc_text for x in ["21 条来源", "18 项关键参数", "Medtronic unpublished data", "23 Fr"]))
    package_text = json.dumps(package, ensure_ascii=False)
    check("micra_no_stale_package_claims", all(x not in package_text for x in ["无AV2专属已发表临床", "AV2无已发表专属临床", "includes legacy/other Micra?"]) and "Micra AV2 exact-brand query snapshot" in package_text)

    micra_queue = next(x for x in queue["first_batch"] if x["product"] == "Medtronic Micra AV2")
    micra_portfolio = next(x for x in portfolio["products"] if x["file"] == "02-MICRA-AV2.json")
    check("micra_queue_and_portfolio", micra_queue["status"] == "verified_research_increment" and micra_portfolio["sources"] == 21 and micra_portfolio["key_parameters"] == 18 and micra_portfolio["direct_model_papers"] == 6 and portfolio["summary"]["micra_av2_large_comparative_outcome_studies_established"] == 0)

    unresolved = []
    for node in walk(package):
        refs = list(node.get("source_ids", [])) if isinstance(node.get("source_ids"), list) else []
        if isinstance(node.get("primary_source_id"), str):
            refs.append(node["primary_source_id"])
        unresolved.extend(x for x in refs if isinstance(x, str) and x not in source_ids)
    check("micra_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/02-MICRA-AV2.json", "docs/data/flagship/02-MICRA-AV2.json")
    check("micra_structural_gate", report is not None and not report.fails and not error, fails=report.fails if report else [])

    targets = [ROOT / "docs/data/flagship/02-MICRA-AV2.json", ROOT / "docs/data/flagship/02-MICRA-AV2.research-package-v1.json"]
    before = [p.read_bytes() for p in targets]
    run = subprocess.run([sys.executable, str(ROOT / "research/phase-ii-agent02/upgrade_micra_av2.py")], cwd=ROOT, capture_output=True, text=True)
    after = [p.read_bytes() for p in targets]
    check("micra_upgrade_idempotent", run.returncode == 0 and before == after, exit_code=run.returncode, stderr=run.stderr[-500:])

    trajectory = load("research/phase-ii-agent02/test-trajectory.json")
    current = next((r for r in trajectory["runs"] if r["command"] == "current worktree with Micra AV2 upgrade: all 15 flagship test files"), None)
    baseline = next((r for r in trajectory["runs"] if r["command"] == "controlled baseline with original Micra AV2 data: all 15 flagship test files"), None)
    expected = (223, 200, 8, 15)
    current_values = tuple(current[k] for k in ["collected", "passed", "skipped", "failed"]) if current else None
    baseline_values = tuple(baseline[k] for k in ["collected", "passed", "skipped", "failed"]) if baseline else None
    check("micra_full_group_controlled_regression", current_values == expected and baseline_values == expected and trajectory["expanded_full_flagship_file_group"]["same_failure_nodes"] is True, current=current_values, baseline=baseline_values)
    check("micra_no_production_or_missing_document_claims", all(x in package["phase-ii-agent02_upgrade"]["not_claimed"] for x in ["生产部署", "S161批准信/SSED已取得", "完整IFU/MRI手册已取得", "厂商未发表声明已独立验证"]))
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v22/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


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
