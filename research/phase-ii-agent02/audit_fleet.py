#!/usr/bin/env python3
"""Reproduce the 200-record fleet audit without treating draft status as deep research."""
from __future__ import annotations
import collections
import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FLEET = ROOT / "docs/data/flagship-fleet"
OUT = ROOT / "research/phase-ii-agent02/fleet-audit-v1.json"
NOW = "2026-12-22T18:00:40Z"
PRIORITY = re.compile(r"Philips|GE HealthCare|Dräger|Draeger|Mindray|Nihon Kohden|Masimo|Medtronic|Getinge|Hamilton|ZOLL|Fisher.*Paykel|Edwards|Boston Scientific|Abbott|Baxter|\bBD\b|Siemens|Fujifilm|Terumo|Dexcom|Comen|科曼", re.I)
SCOPE = re.compile(r"monitor|monitoring|vital signs|ECG|electrocard|Holter|oximet|SpO2|blood pressure|hemodynamic|haemodynamic|capnograph|ventilat|respirat|oxygen|defibrill|\bAED\b|infusion|syringe|neonatal|infant|fetal|ECMO|dialysis|hemodialysis|blood purification|ultrasound|echocardi|electrophysi|ablation|cardiac|cardiovascular|heart|glucose|continuous glucose|CGM|wearable|analy[sz]er|assay|diagnostic|test system|medical image|imaging|MRI|magnetic resonance|computed tomography|\bCT\b|sensor|sleep|peak flow", re.I)
AGENT01 = re.compile(r"surgical|surgery|suture|staple|stapler|laparoscopic|robotic|orthop|spinal|spine|knee|dental|ureteroscope|hysteroscope|endoscopy|wound|bone|vertebr|tendon|ligament", re.I)


def main() -> None:
    index = json.loads((FLEET / "INDEX.json").read_text(encoding="utf-8"))
    records = []
    for path in sorted(FLEET.glob("*.json")):
        if path.name == "INDEX.json" or path.name.endswith(".research-package-v1.json"):
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        package_path = path.with_name(path.stem + ".research-package-v1.json")
        package = json.loads(package_path.read_text(encoding="utf-8"))
        quality = data.get("quality", {})
        checks = {c["id"]: c for c in quality.get("checks", [])}
        detail = lambda key: checks.get(key, {}).get("detail", {})
        text = " ".join(str(data.get(k, "")) for k in ["title_en", "device_description"])
        manufacturer = str(data.get("identity", {}).get("manufacturer", ""))
        scope = "out_of_scope_agent01_candidate" if AGENT01.search(text) else "agent02_scope_candidate" if SCOPE.search(text) else "review_required"
        records.append({
            "file": path.stem, "product_id": data.get("product_id"), "slug": data.get("slug"),
            "title_en": data.get("title_en"), "manufacturer": manufacturer,
            "k_numbers": data.get("identity", {}).get("k_numbers", []),
            "product_code": data.get("identity", {}).get("product_code"),
            "fleet_status": data.get("fleet_status"), "quality_verdict": quality.get("verdict"),
            "quality_review_status": quality.get("review_status"),
            "founder_review_status": data.get("fleet", {}).get("review_status"),
            "checks_passed": quality.get("checks_passed"), "checks_total": quality.get("checks_total"),
            "sources": len(data.get("sources", [])), "parameters": len(package.get("key_parameters", [])),
            "components": len(package.get("components", [])),
            "verified_claims": detail("evidence_claims_min2").get("claims_verified", 0),
            "verification_rate": detail("evidence_verification_rate").get("verification_rate"),
            "udi_matched": checks.get("udi_matched", {}).get("ok") is True,
            "udi_di": data.get("identity", {}).get("udi_di") or "",
            "model_510k_present": bool(data.get("identity", {}).get("model_510k")),
            "pdf_present_recorded": checks.get("pdf_present", {}).get("ok") is True,
            "pdf_sha256": detail("pdf_present").get("sha256"), "pdf_bytes": detail("pdf_present").get("bytes"),
            "text_extracted": checks.get("text_extracted", {}).get("ok") is True,
            "pdf_pages": detail("text_extracted").get("pages"),
            "needs_ocr_pages": detail("ocr_fully_extracted").get("needs_ocr_pages", []),
            "pdf_candidate_generated": checks.get("pdf_candidate_generated", {}).get("ok") is True,
            "publication_candidates": detail("candidates_any").get("publications", 0),
            "trial_candidates": detail("candidates_any").get("trials", 0),
            "patent_candidates": detail("candidates_any").get("patents", 0),
            "rd_questions": len(package.get("rd_questions", [])),
            "source_grades": sorted({str(s.get("grade", "")) for s in data.get("sources", [])}),
            "priority_manufacturer_match": bool(PRIORITY.search(text + " " + manufacturer)),
            "scope_rule_candidate": scope,
        })

    count = lambda pred: sum(1 for r in records if pred(r))
    duplicates = {}
    for key in ["product_id", "slug", "udi_di"]:
        values = [r[key] for r in records if r.get(key)]
        duplicates[key] = sorted(k for k, v in collections.Counter(values).items() if v > 1)
    k_values = [k for r in records for k in r["k_numbers"]]
    duplicates["k_numbers"] = sorted(k for k, v in collections.Counter(k_values).items() if v > 1)
    rates = [r["verification_rate"] for r in records if isinstance(r["verification_rate"], (int, float))]
    out = {
        "schema": "medradar.phase-ii.fleet-audit.v1", "generated_at": NOW,
        "source_index": {"path": "docs/data/flagship-fleet/INDEX.json", "generated_at": index.get("generated_at"), "declared_count": index.get("count"), "rows": len(index.get("rows", []))},
        "summary": {
            "product_dossiers": len(records), "research_packages": len(list(FLEET.glob("*.research-package-v1.json"))),
            "index_verified": count(lambda r: r["fleet_status"] == "verified"),
            "draft_passed": count(lambda r: r["quality_verdict"] == "draft_passed"),
            "draft_partial": count(lambda r: r["quality_verdict"] == "draft_partial"),
            "unreviewed_draft": count(lambda r: r["quality_review_status"] == "unreviewed_draft"),
            "founder_approved_auto_verified": count(lambda r: r["founder_review_status"] == "founder_approved_auto_verified"),
            "founder_approved_draft_partial": count(lambda r: r["founder_review_status"] == "founder_approved_draft_partial"),
            "deep_research_completed": 0,
            "deep_research_rule": "200/200 quality.review_status=unreviewed_draft，200/200 rd_questions为空，所有来源为C；故深度研究完成数记0，不把fleet_status=verified当深度完成。",
            "pdf_present_recorded": count(lambda r: r["pdf_present_recorded"]),
            "text_extracted": count(lambda r: r["text_extracted"]),
            "local_source_pdfs_in_fleet_directory": len(list(FLEET.glob("*.pdf"))),
            "pdf_candidate_generated": count(lambda r: r["pdf_candidate_generated"]),
            "udi_matched": count(lambda r: r["udi_matched"]),
            "udi_di_present": count(lambda r: bool(r["udi_di"])),
            "model_510k_present": count(lambda r: r["model_510k_present"]),
            "parameters_present": count(lambda r: r["parameters"] > 0),
            "components_present": count(lambda r: r["components"] > 0),
            "rd_questions_present": count(lambda r: r["rd_questions"] > 0),
            "publication_candidates_present": count(lambda r: r["publication_candidates"] > 0),
            "trial_candidates_present": count(lambda r: r["trial_candidates"] > 0),
            "patent_candidates_present": count(lambda r: r["patent_candidates"] > 0),
            "ocr_fully_extracted": count(lambda r: not r["needs_ocr_pages"]),
            "sources_total": sum(r["sources"] for r in records),
            "parameters_total": sum(r["parameters"] for r in records),
            "verified_claims_total": sum(r["verified_claims"] for r in records),
            "parameter_coverage": round(count(lambda r: r["parameters"] > 0) / len(records), 4),
            "udi_coverage": round(count(lambda r: r["udi_matched"]) / len(records), 4),
            "publication_candidate_coverage": round(count(lambda r: r["publication_candidates"] > 0) / len(records), 4),
            "trial_candidate_coverage": round(count(lambda r: r["trial_candidates"] > 0) / len(records), 4),
            "patent_candidate_coverage": round(count(lambda r: r["patent_candidates"] > 0) / len(records), 4),
            "checks_passed_distribution": dict(sorted(collections.Counter(r["checks_passed"] for r in records).items())),
            "verification_rate_min": min(rates), "verification_rate_median": statistics.median(rates), "verification_rate_max": max(rates),
            "all_source_rows_grade_C": all(r["source_grades"] == ["C"] for r in records),
            "priority_manufacturer_matches": count(lambda r: r["priority_manufacturer_match"]),
            "agent02_scope_candidates_rule_based": count(lambda r: r["scope_rule_candidate"] == "agent02_scope_candidate"),
            "agent01_candidates_rule_based": count(lambda r: r["scope_rule_candidate"] == "out_of_scope_agent01_candidate"),
            "scope_review_required": count(lambda r: r["scope_rule_candidate"] == "review_required"),
        },
        "duplicates": duplicates,
        "quality_caveats": [
            "fleet_status=verified与quality_verdict=draft_passed是批量草稿状态，不等于人工审核或深度研究完成。",
            "200份PDF有读取和哈希记录，但fleet目录本身不含原始PDF；外部缓存是否仍可读取需另行验收。",
            "publication/trial/patent为候选数量，不是型号级直接证据；没有候选不等于不存在。",
            "参数和引文主要核对原文逐字存在性与页码，叙述摘要未逐句独立复核。",
            "scope_rule_candidate只是关键词分派线索，不是医学品类最终判定；Agent 01/02边界需逐款复核。",
        ],
        "records": records,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
