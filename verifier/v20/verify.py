#!/usr/bin/env python3
"""Verify the Evita V800 research increment and append every run."""
from __future__ import annotations
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v20.log"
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
    base = load("docs/data/flagship/07-EVITA-V800.json")
    package = load("docs/data/flagship/07-EVITA-V800.research-package-v1.json")
    queue = load("research/phase-ii-agent02/research-queue-v1.json")
    portfolio = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_ids = [s["id"] for s in sources]
    claims = {p["claim_id"]: p for p in params}
    check("evita_counts", len(sources) == 14 and len(params) == 26, sources=len(sources), parameters=len(params))
    check("evita_unique_ids_and_boundaries", len(source_ids) == len(set(source_ids)) and len(claims) == len(params) and len(package["boundaries"]) == len(set(package["boundaries"])))
    source_map = {s["id"]: s for s in sources}
    check("fda_original_urls", source_map["V13"]["url"].endswith("pdf25/K253647.pdf") and source_map["V14"]["url"].endswith("pdf22/K222024.pdf"))
    check("mirror_not_primary", all(p.get("primary_source_id") != "V12" for p in params))
    unresolved = []
    for node in walk(package):
        for ref in node.get("source_ids", []) if isinstance(node.get("source_ids"), list) else []:
            if isinstance(ref, str) and ref not in source_ids:
                unresolved.append(ref)
        primary = node.get("primary_source_id")
        if isinstance(primary, str) and primary not in source_ids:
            unresolved.append(primary)
    check("evita_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/07-EVITA-V800.json", "docs/data/flagship/07-EVITA-V800.json")
    check("evita_structural_gate", report is not None and not report.fails and not error, fails=report.fails if report else [])
    all_text = json.dumps({"base": base, "package": package}, ensure_ascii=False)
    check("k222024_platform_evolution", all(x in all_text for x in ["K093633", "PC-based Cockpit", "Embedded Control Display", "PS500", "GS500"]) and claims["EVITA-C021"]["primary_source_id"] == "V14" and "pdf22/K222024.pdf" in claims["EVITA-C021"]["primary_source_url"])
    check("no_stale_mirror_or_flow_claims", "官方 FDA PDF 本环境未下载" not in all_text and "旧记录最大流量180 L/min未核实" not in all_text)
    check("k253647_software_migration", all(x in all_text for x in ["Java", "MATLAB/Simulink", "算法行为", "软件V&V"]))
    check("k253647_alarm_and_operations", all(x in all_text for x in ["Autoset", "Pplat", "Pdrive", "Cstat", "NTP", "服务器触发"]))
    check("decelerating_flow_not_new_mode", "只是设置项" in all_text and "K180098" in all_text)
    check("ps500_maintenance_not_runtime", "由4年延至6年" in all_text and "维护周期不是单次续航" in all_text and base["specifications"]["battery_runtime"]["ps500_lfp"] == "无GS500 240分钟；带GS500 120分钟" and base["specifications"]["battery_runtime"]["internal_nimh"] == "无GS500 30分钟；带GS500 15分钟")
    flow = base["specifications"]["flow_domain_boundary"]
    check("four_flow_domains", flow["inspiratory_flow_setting"].startswith("成人2–120") and "180 L/min" in flow["performance_max_inspiratory_flow"] and "−180" in flow["displayed_waveform_flow"] and "成人2–80" in flow["o2_therapy_constant_flow"])
    check("flow_overcorrection_fixed", "旧‘只是波形误读’的纠正过度" in claims["EVITA-C018"]["chinese_explanation"] and "Performance data" in claims["EVITA-C018"]["original_excerpt"] and "Waveform displays" in claims["EVITA-C018"]["original_excerpt"])
    check("clinical_boundary", package["clinical_evidence"]["product_specific_studies"] == [] and package["clinical_evidence"]["pubmed_search_2026_12_20"]["hits"] == 0 and "不是临床优效" in all_text)
    evita_queue = next(x for x in queue["first_batch"] if x["product"] == "Dräger Evita V800")
    evita_portfolio = next(x for x in portfolio["products"] if x["file"] == "07-EVITA-V800.json")
    check("evita_queue_and_portfolio", evita_queue["status"] == "verified_research_increment" and evita_portfolio["sources"] == 14 and evita_portfolio["key_parameters"] == 26 and portfolio["summary"]["evita_sources_after_upgrade"] == 14 and portfolio["summary"]["evita_parameters_after_upgrade"] == 26)
    trajectory = load("research/phase-ii-agent02/test-trajectory.json")
    current = next((r for r in trajectory["runs"] if r["command"] == "current worktree with Evita upgrade: 96 targeted tests"), None)
    baseline = next(r for r in trajectory["runs"] if r["command"] == "controlled baseline with original MX850 data and full fleet directory")
    check("evita_no_new_regressions", current is not None and (current["passed"], current["skipped"], current["failed"]) == (82, 8, 6) and (baseline["passed"], baseline["skipped"], baseline["failed"]) == (82, 8, 6), current=current)
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v20/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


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
