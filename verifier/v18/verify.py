#!/usr/bin/env python3
"""Verify the Phase II Agent 02 MX850 evidence increment and append every run."""
from __future__ import annotations
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.flagship_evidence_check import check_file  # noqa: E402
LOG = ROOT / "verifier/runs/phase-ii-agent02-v18.log"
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


def pdf_page(path: Path, page: int) -> str:
    result = subprocess.run(["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(path), "-"], check=True, capture_output=True, text=True)
    return result.stdout


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    base = load("docs/data/flagship/06-INTELLIVUE-MX850.json")
    package = load("docs/data/flagship/06-INTELLIVUE-MX850.research-package-v1.json")
    bench = load("research/phase-ii-agent02/pmc11096657-monitor-benchmark-v1.json")
    increment = load("research/phase-ii-agent02/paper-associations-increment-v1.json")
    audit = load("research/phase-ii-agent02/portfolio-audit-v1.json")
    live = load("research/phase-ii-agent02/live-flagship-probe-v1.json")
    manifest = load("research/phase-ii-agent02/source-document-manifest-v1.json")
    sources = base["sources"]
    params = package["key_parameters"]
    source_ids = [s["id"] for s in sources]
    claim_ids = [p["claim_id"] for p in params]
    check("source_and_parameter_counts", len(sources) == 16 and len(params) == 20, sources=len(sources), parameters=len(params))
    check("unique_source_and_claim_ids", len(source_ids) == len(set(source_ids)) and len(claim_ids) == len(set(claim_ids)))
    check("unique_evidence_boundaries", len(package["boundaries"]) == len(set(package["boundaries"])), boundaries=len(package["boundaries"]))
    check("new_source_urls", all(s in source_ids and next(x for x in sources if x["id"] == s)["url"].startswith("http") for s in [f"X{i}" for i in range(10, 17)]))
    unresolved = []
    for node in walk(package):
        refs = []
        if isinstance(node.get("source_ids"), list): refs.extend(x for x in node["source_ids"] if isinstance(x, str))
        if isinstance(node.get("primary_source_id"), str): refs.append(node["primary_source_id"])
        unresolved.extend(x for x in refs if x not in source_ids)
    check("research_package_references_resolve", not unresolved, unresolved=unresolved)
    report, error = check_file(ROOT / "docs/data/flagship/06-INTELLIVUE-MX850.json", "docs/data/flagship/06-INTELLIVUE-MX850.json")
    check("existing_structural_gate_no_fail", bool(report) and not report.fails and not error, fails=report.fails if report else [], warnings=[x[0] for x in report.warns] if report else [])
    c004 = next(p for p in params if p["claim_id"] == "MX850-C004")
    check("dimensions_verified_with_pages", c004["verification_status"] == "verified" and c004["page_number"] == 508 and c004["source_ids"] == ["X13", "X14"] and "11 kg" in c004["value"] and "544×388×217 mm" in c004["value"], claim=c004["claim_id"], page=c004["page_number"], status=c004["verification_status"])
    reg = {r["k"]: r for r in base["regulatory"]["k_numbers"]}
    check("k221348_interfaces", all(x in reg["K221348"]["changes"] for x in ["867184", "867185", "867186", "IRMA/ISA", "SedLine"]))
    check("k231671_p01_alarm_changes", all(x in reg["K231671"]["changes"] for x in ["P.01", "Philips 2021", "Visual Patient", "Global Alarm Off"]))
    k251702 = reg["K251702"]["changes"]
    check("k251702_r00_flotrac_and_module_exit", all(x in k251702 for x in ["R.00.01", "867409", "AlarmsOffAtStart", "M1019A", "M1013A", "M1014A"]))
    transport = [x for x in base["conflicts"] if x["topic"] == "K251702院内转运适用性内部冲突"]
    check("transport_conflict_preserved", len(transport) == 1 and "additionally intended" in transport[0]["detail"] and "not intended" in transport[0]["detail"])
    publication = (ROOT / "docs/flagship-001/06-INTELLIVUE-MX850/publication-v1-zh.md").read_text(encoding="utf-8")
    check("transport_conflict_in_publication", "物理页 5" in publication and "物理页 9" in publication and "保留 conflict" in publication)
    devices = bench["devices"]
    detected = sum(d["vt_detected"] for d in devices)
    missed = sum(d["vt_not_detected"] for d in devices)
    false_total = sum(d["false_alarms"] for d in devices)
    check("six_exact_models", len(devices) == 6 and len({(d["model"], d["software_version"]) for d in devices}) == 6)
    check("table3_reconciliation", detected == 282 and missed == 60 and detected + missed == 342 and bench["derived_checks"]["paper_reported_cumulative_alarms"] == 338 and "内部" in bench["derived_checks"]["source_internal_discrepancy"], detected=detected, missed=missed, narrative=338)
    check("false_alarm_reconciliation", false_total == 1717 and bench["methods"]["false_alarm_dataset"]["patient_hours"] == 205 and all(sum(d["false_alarms_by_type"].values()) == d["false_alarms"] for d in devices), false_alarms=false_total, patient_hours=205)
    check("per_device_vt_opportunities", all(d["vt_detected"] + d["vt_not_detected"] == 57 for d in devices))
    check("false_positive_rates_recompute", all(round(d["false_alarms"] / 205, 2) == d["false_alarms_per_patient_hour"] for d in devices))
    mx430 = next(d for d in devices if d["manufacturer"] == "Philips" and d["model"] == "IntelliVue MX430")
    adjacent = package["clinical_evidence"]["adjacent_model_benchmark"]
    check("mx430_not_mx850", mx430["software_version"] == "M.04.00-149" and mx430["vt_detected"] == 43 and mx430["false_alarms"] == 304 and adjacent["studied_model"] == "Philips IntelliVue MX430" and adjacent["target_model"] == "Philips IntelliVue MX850" and package["clinical_evidence"]["product_specific_studies"] == [])
    links = increment["papers"][0]
    check("paper_increment_six_candidates", len(links["candidate_exact_model_links"]) == 6 and links["existing_product_links"][0]["association_level"] == "adjacent_model_direct")
    check("live_ten_flagships", live["http_200"] == 10 and live["total"] == 10 and all(r.get("http") == 200 for r in live["rows"]))
    summary = audit["summary"]
    check("portfolio_scope_and_counts", summary["main_product_dossiers"] == 10 and summary["in_scope"] == 8 and summary["out_of_scope_agent01"] == 2 and summary["complete_dossier"] == 1 and summary["verified_basic_dossier"] == 9)
    prose = "\n".join((ROOT / p).read_text(encoding="utf-8") for p in ["docs/flagship-001/06-INTELLIVUE-MX850/README.md", "docs/flagship-001/06-INTELLIVUE-MX850/deep-read-20min.md", "docs/flagship-001/06-INTELLIVUE-MX850/publication-v1-zh.md"])
    stale = [x for x in ["完整IFU仍待取得", "具体变更需取得各文件原文", "需GE/Philips", "完整 Philips MX850 IFU/技术数据原文与页码（越南 MOH 403）仍待取得"] if x in prose]
    check("no_stale_missing_claims_or_manufacturer_typo", not stale, stale=stale)
    cache = Path(os.environ.get("MEDRADAR_SOURCE_CACHE", str(ROOT.parent / "medradar-sources")))
    paths = {"X13": cache / "MX750-MX850-IFU-fr.pdf", "X14": cache / "MX750-MX850-TDS.pdf"}
    check("source_cache_present", all(p.is_file() for p in paths.values()), cache=str(cache), instruction="Set MEDRADAR_SOURCE_CACHE to the directory containing the two named PDFs")
    if all(p.is_file() for p in paths.values()):
        for doc in manifest["documents"]:
            path = paths[doc["source_id"]]
            check(doc["source_id"] + "_hash_and_pages", sha256(path) == doc["sha256"] and doc["pages"] > 0, sha256=sha256(path), pages=doc["pages"])
        expected = {
            "X13": {508: ["Moniteur MX850", "11 kg", "544 x 388 x 217 mm"], 510: ["0 à 40", "0 à 35", "IP21"], 515: ["< 200 W", "100 à 240", "50/60 Hz"], 520: ["10Base-T", "USB 2.0 full-speed", "500 mA"], 521: ["13,56 MHz", "56 V", "45 W"], 524: ["6 ports externes", "USB 3.0"], 525: ["1920 x 1080", "476,6", "0,248"]},
            "X14": {11: ["MX850 Monitor", "11 kg", "544 x 388 x 217 mm", "<200-W average", "100 to 240 V"], 20: ["4522 991 51321", "SEP 2019"]},
        }
        for sid, pages in expected.items():
            for page, tokens in pages.items():
                text = pdf_page(paths[sid], page)
                missing = [token for token in tokens if token not in text]
                check(f"{sid}_physical_page_{page}", not missing, missing=missing)
    return 0 if all(c["ok"] for c in CHECKS) else 1


def append_run(command: str, exit_code: int, error: str = "") -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    passed = sum(c["ok"] for c in CHECKS)
    values = {"checks": len(CHECKS), "passed": passed, "failed": len(CHECKS) - passed}
    with LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(), "command": command, "exit_code": exit_code, "values": values, "error": error}, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    command = "python3 verifier/v18/verify.py"
    try:
        code = main()
        append_run(command, code)
        raise SystemExit(code)
    except SystemExit:
        raise
    except Exception as exc:
        check("unhandled_exception", False, error=f"{type(exc).__name__}: {exc}")
        traceback.print_exc()
        append_run(command, 2, f"{type(exc).__name__}: {exc}")
        raise SystemExit(2)
