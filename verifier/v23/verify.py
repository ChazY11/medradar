#!/usr/bin/env python3
"""Verify the TriClip G4 research increment and append every run."""
from __future__ import annotations

import datetime as dt
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v23.log"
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
    base = load("docs/data/flagship/03-TRICLIP-G4.json")
    package = load("docs/data/flagship/03-TRICLIP-G4.research-package-v1.json")
    queue = load("research/phase-ii-agent02/research-queue-v1.json")
    portfolio = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_map = {s["id"]: s for s in sources}
    source_ids = [s["id"] for s in sources]
    claims = {p["claim_id"]: p for p in params}
    check("triclip_counts", len(sources) == 16 and len(params) == 19, sources=len(sources), parameters=len(params))
    check("triclip_unique_ids_and_boundaries", len(source_ids) == len(set(source_ids)) and len(claims) == len(params) and len(package["boundaries"]) == len(set(package["boundaries"])))
    models = base["identity"]["delivery_models"]
    check("triclip_exact_delivery_identity", [x["model"] for x in models] == ["TCDS0301-NT", "TCDS0301-NTW", "TCDS0301-XT", "TCDS0301-XTW"] and [x["udi_di"] for x in models] == ["05415067047700", "05415067047724", "05415067047731", "05415067047755"] and "g5_separate_generation" in base["identity"])

    ifu = source_map["T13"]
    ifu_doc = next(x for x in package["fda_documents"] if x["doc_id"] == "P230007C")
    check("triclip_original_ifu", ifu["type"] == "original_ifu" and "56页" in ifu["note"] and "EL2140056" in ifu["note"] and ifu_doc["pages"] == 56 and "component" in base["identity"]["g4_clip_implant_status"] and "not proof" in base["identity"]["g4_clip_implant_status"])
    dimensions = claims["TRICLIP-G4-C010"]
    check("triclip_four_size_dimensions", dimensions["page_number"] == 4 and all(x in dimensions["value"] for x in ["4 mm", "6 mm", "9 mm", "12 mm", "17 mm", "22 mm", "20 mm", "25 mm", "120°", "180°"]) and "不同角度和定义" in dimensions["chinese_explanation"])
    check("triclip_working_lengths", claims["TRICLIP-G4-C011"]["page_number"] == 4 and all(x in claims["TRICLIP-G4-C011"]["value"] for x in ["109.5 cm", "5.3 mm/16 Fr", "80.0 cm", "8.4 mm/25 Fr"]))
    operations = "\n".join(json.dumps(claims[f"TRICLIP-G4-C{n:03d}"], ensure_ascii=False) for n in range(12, 16))
    check("triclip_ifu_operations_and_contraindications", all(x in operations for x in ["同时或分别", "镍钛", "钴铬", "即时心血管外科支持", "非无菌"]))

    approval = base["regulatory"]["approval_letter"]
    check("triclip_approval_pas_boundary", approval["source_id"] == "T14" and approval["annual_model_level_distribution_data_required"] is True and approval["continued_followup_through_years"] == 5 and "不等于5年结果" in approval["boundary"])
    mri = claims["TRICLIP-G4-C016"]
    check("triclip_mri_source_boundary", mri["primary_source_id"] == "T16" and all(x in mri["value"] for x in ["1.5/3 T", "40 T/m", "2 W/kg", "3.1°C", "40 mm"]) and "不冒充美国IFU原文" in mri["chinese_explanation"])

    mix = package["clinical_evidence"]["triluminate_pivotal"]["device_generation_mix"]
    check("triclip_mixed_generation_trial", mix["primary_350_device_arm"] == {"legacy_triclip": 81, "g4": 91} and mix["full_randomized_cohort"]["total"] == 572 and mix["full_randomized_cohort"]["tteer_with_device_detail"] == 281 and mix["full_randomized_cohort"]["legacy_triclip"] == 84 and mix["full_randomized_cohort"]["g4"] == 197 and "G4-only临床试验" in package["phase-ii-agent02_upgrade"]["not_claimed"])
    full = package["clinical_evidence"]["full_randomized_cohort_cms"]
    check("triclip_full_cohort_not_mixed", full["n"] == 572 and full["kccq_improvement"] == "16.5 vs 3.3" and full["tr_moderate_or_less_30d"] == "92.4% vs 6.3%" and "do not mix" in full["boundary"])

    doc_text = "\n".join((ROOT / f"docs/flagship-001/03-TRICLIP-G4/{name}").read_text(encoding="utf-8") for name in ["README.md", "publication-v1-zh.md", "deep-read-20min.md", "udi-family-status.md"])
    check("triclip_chinese_docs_current", all(x in doc_text for x in ["16 条来源", "19 项关键参数", "56 页", "legacy 84", "G4 197", "EL2140056"]))
    triclip_queue = next(x for x in queue["first_batch"] if x["product"] == "Abbott TriClip G4")
    triclip_portfolio = next(x for x in portfolio["products"] if x["file"] == "03-TRICLIP-G4.json")
    check("triclip_queue_and_portfolio", triclip_queue["status"] == "verified_research_increment" and triclip_portfolio["sources"] == 16 and triclip_portfolio["key_parameters"] == 19 and triclip_portfolio["direct_model_papers"] == 4 and triclip_portfolio["g4_only_trial_claimed"] is False)

    unresolved = []
    for node in walk(package):
        refs = list(node.get("source_ids", [])) if isinstance(node.get("source_ids"), list) else []
        if isinstance(node.get("primary_source_id"), str):
            refs.append(node["primary_source_id"])
        unresolved.extend(x for x in refs if isinstance(x, str) and x not in source_ids)
    check("triclip_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/03-TRICLIP-G4.json", "docs/data/flagship/03-TRICLIP-G4.json")
    check("triclip_structural_gate", report is not None and not report.fails and not error, fails=report.fails if report else [])

    targets = [ROOT / "docs/data/flagship/03-TRICLIP-G4.json", ROOT / "docs/data/flagship/03-TRICLIP-G4.research-package-v1.json"]
    before = [p.read_bytes() for p in targets]
    run = subprocess.run([sys.executable, str(ROOT / "research/phase-ii-agent02/upgrade_triclip_g4.py")], cwd=ROOT, capture_output=True, text=True)
    after = [p.read_bytes() for p in targets]
    check("triclip_upgrade_idempotent", run.returncode == 0 and before == after, exit_code=run.returncode, stderr=run.stderr[-500:])

    trajectory = load("research/phase-ii-agent02/test-trajectory.json")
    current = next((r for r in trajectory["runs"] if r["command"] == "current worktree with TriClip G4 upgrade: all 15 flagship test files"), None)
    values = tuple(current[k] for k in ["collected", "passed", "skipped", "failed"]) if current else None
    check("triclip_controlled_regression", values == (223, 200, 8, 15) and trajectory["triclip_full_group_followup"]["same_failure_nodes"] is True, current=values)
    check("triclip_nonclaims", all(x in package["phase-ii-agent02_upgrade"]["not_claimed"] for x in ["生产部署", "独立植入物UDI已锁定", "TRILUMINATE 5年结果已公开", "G4-only临床试验", "HAS MRI转述等同FDA原文"]))
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v23/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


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
