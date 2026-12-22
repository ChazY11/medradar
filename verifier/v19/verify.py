#!/usr/bin/env python3
"""Run all v18 checks plus the corrected 200-record fleet acceptance."""
from __future__ import annotations
import datetime as dt
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "verifier/runs/phase-ii-agent02-v19.log"
CHECKS: list[dict] = []


def check(name: str, ok: bool, **values) -> None:
    row = {"name": name, "ok": bool(ok), **values}
    CHECKS.append(row)
    print(("PASS" if ok else "FAIL") + " " + name + " " + json.dumps(values, ensure_ascii=False, sort_keys=True))


def main() -> int:
    spec = importlib.util.spec_from_file_location("phase2_v18", ROOT / "verifier/v18/verify.py")
    v18 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v18)
    code_v18 = v18.main()
    CHECKS.extend(v18.CHECKS)
    fleet = json.loads((ROOT / "research/phase-ii-agent02/fleet-audit-summary-v1.json").read_text(encoding="utf-8"))
    portfolio = json.loads((ROOT / "research/phase-ii-agent02/portfolio-audit-v1.json").read_text(encoding="utf-8"))
    s = fleet["summary"]
    check("fleet_index_and_file_counts", fleet["source_index"]["declared_count"] == 200 and fleet["source_index"]["rows"] == 200 and s["product_dossiers"] == 200 and s["research_packages"] == 200)
    check("fleet_quality_not_deep_research", s["index_verified"] == 199 and s["draft_passed"] == 199 and s["draft_partial"] == 1 and s["unreviewed_draft"] == 200 and s["deep_research_completed"] == 0)
    expected = {"parameters_present": 165, "udi_matched": 11, "publication_candidates_present": 76, "trial_candidates_present": 49, "patent_candidates_present": 3, "ocr_fully_extracted": 127}
    check("fleet_coverage_exact", all(s[k] == v for k, v in expected.items()), values={k: s[k] for k in expected})
    totals = {"sources_total": 1000, "parameters_total": 754, "verified_claims_total": 2353}
    check("fleet_totals_reconcile", all(s[k] == v for k, v in totals.items()) and s["all_source_rows_grade_C"], values={k: s[k] for k in totals})
    check("fleet_pdf_record_vs_local_files", s["pdf_present_recorded"] == 200 and s["text_extracted"] == 200 and s["pdf_candidate_generated"] == 200 and s["local_source_pdfs_in_fleet_directory"] == 0)
    check("fleet_no_programmatic_duplicates", all(not v for v in fleet["duplicates"].values()), duplicates=fleet["duplicates"])
    check("priority_manufacturer_false_positive_removed", s["priority_manufacturer_matches"] == 17 and fleet["priority_false_positive_example"]["priority_manufacturer_match"] is False and "abdominal" in fleet["priority_false_positive_example"]["reason"])
    check("scope_queue_counts", s["agent02_scope_candidates_rule_based"] == 44 and s["agent01_candidates_rule_based"] == 34 and s["scope_review_required"] == 122)
    check("dual_directory_portfolio_corrected", portfolio["summary"]["fleet_product_dossiers"] == 200 and portfolio["summary"]["main_product_dossiers"] == 10 and "漏掉docs/data/flagship-fleet" in portfolio["count_clarification"]["correction"])
    trajectory = json.loads((ROOT / "verifier/runs/phase-ii-agent02-test-trajectory.json").read_text(encoding="utf-8"))
    current = next(r for r in trajectory["runs"] if r["command"] == "current worktree: 96 targeted tests")
    baseline = next(r for r in trajectory["runs"] if r["command"] == "controlled baseline with original MX850 data and full fleet directory")
    outcome = (82, 8, 6)
    check("controlled_baseline_same_regressions", trajectory["current_equals_final_baseline"] and (current["passed"], current["skipped"], current["failed"]) == outcome and (baseline["passed"], baseline["skipped"], baseline["failed"]) == outcome, current=outcome, baseline=outcome)
    return 0 if code_v18 == 0 and all(c["ok"] for c in CHECKS) else 1


def append_run(exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": "python3 verifier/v19/verify.py", "exit_code": exit_code, "values": {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}, "error": error}, ensure_ascii=False) + "\n")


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
