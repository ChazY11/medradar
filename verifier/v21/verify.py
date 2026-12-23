#!/usr/bin/env python3
"""Verify the Masimo Root 9695 research increment and append every run."""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v21.log"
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
    base = load("docs/data/flagship/10-MASIMO-ROOT.json")
    package = load("docs/data/flagship/10-MASIMO-ROOT.research-package-v1.json")
    queue = load("research/phase-ii-agent02/research-queue-v1.json")
    portfolio = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_ids = [s["id"] for s in sources]
    claims = {p["claim_id"]: p for p in params}
    check("root_counts", len(sources) == 10 and len(params) == 19, sources=len(sources), parameters=len(params))
    check("root_unique_ids_and_boundaries", len(source_ids) == len(set(source_ids)) and len(claims) == len(params) and len(package["boundaries"]) == len(set(package["boundaries"])))
    target = base["target_configuration"]
    check("root_9695_exact_target", target["model"] == "9695" and target["udi_dis"] == ["00843997011907", "00843997013666"] and target["integrated_functions"] == ["NIBP", "Temperature"] and "SpO2" in target["not_integrated_by_default"] and "Radical-7" in target["external_signal_sources"])
    check("root_title_precise", base["title_zh"].startswith("Masimo Root 9695") and package["title_zh"] == base["title_zh"])

    all_text = json.dumps({"base": base, "package": package}, ensure_ascii=False)
    check("root_regulatory_chain", all(x in all_text for x in ["K140188", "K142394", "K151644", "Radius-7", "内部温度", "NIBP"]))
    check("root_module_provenance", all(x in all_text for x in ["K101680", "K090989", "Welch Allyn", "Zoll R Series"]) and claims["ROOT-C016"]["primary_source_id"] == "R05" and "pdf15/K151644.pdf" in claims["ROOT-C016"]["primary_source_url"])
    check("root_isa_system_boundary", "ISA CO2模块本身可用于道路救护车" in all_text and "Root+ISA系统组合" in all_text and "不用于道路救护车" in all_text)
    check("root_software_license_boundary", all(x in all_text for x in ["Sketch 9899", "Trace 9853", "Trace Renewal 4330", "License duration 1 year"]) and "不证明数据格式" in all_text)
    check("root_page_links_not_invented", claims["ROOT-C015"]["page_number"] == 7 and not claims["ROOT-C015"]["primary_source_url"].endswith("#page=47") and claims["ROOT-C019"]["page_number"] == 4 and claims["ROOT-C016"]["page_number"] is None and not claims["ROOT-C016"]["primary_source_url"].endswith("#page=6"))
    check("root_clinical_and_postmarket_boundary", package["clinical_evidence"]["root_specific"] == [] and "不是Root平台独立临床结局" in all_text and "不是故障率" in all_text and "不是不存在证明" in all_text)

    unresolved = []
    for node in walk(package):
        refs = list(node.get("source_ids", [])) if isinstance(node.get("source_ids"), list) else []
        if isinstance(node.get("primary_source_id"), str):
            refs.append(node["primary_source_id"])
        unresolved.extend(x for x in refs if isinstance(x, str) and x not in source_ids)
    check("root_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/10-MASIMO-ROOT.json", "docs/data/flagship/10-MASIMO-ROOT.json")
    check("root_structural_gate", report is not None and not report.fails and not error, fails=report.fails if report else [])

    root_queue = next(x for x in queue["first_batch"] if x["product"] == "Masimo Root")
    root_portfolio = next(x for x in portfolio["products"] if x["file"] == "10-MASIMO-ROOT.json")
    check("root_queue_and_portfolio", root_queue["status"] == "verified_research_increment" and root_portfolio["sources"] == 10 and root_portfolio["key_parameters"] == 19 and portfolio["summary"]["masimo_root_sources_after_upgrade"] == 10 and portfolio["summary"]["masimo_root_parameters_after_upgrade"] == 19)

    trajectory = load("research/phase-ii-agent02/test-trajectory.json")
    current = next((r for r in trajectory["runs"] if r["command"] == "current worktree with Root 9695 upgrade: 96 targeted tests"), None)
    baseline = next(r for r in trajectory["runs"] if r["command"] == "controlled baseline with original MX850 data and full fleet directory")
    check("root_no_new_regressions", current is not None and (current["passed"], current["skipped"], current["failed"]) == (82, 8, 6) and (baseline["passed"], baseline["skipped"], baseline["failed"]) == (82, 8, 6), current=current)
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v21/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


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
