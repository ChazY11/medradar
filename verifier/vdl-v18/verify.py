#!/usr/bin/env python3
from __future__ import annotations
import csv
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LIB = ROOT / "docs/visual-document-library"
RUN_LOG = ROOT / "verifier/runs/visual-document-library-v18.log"
checks = []

def check(name, condition, detail=""):
    checks.append({"name": name, "passed": bool(condition), "detail": str(detail)})

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    try:
        # Derived inventory files are rebuilt before every acceptance run. This
        # keeps the branch small and proves that the committed roll-up parser,
        # rather than a transferred artifact, produces the complete baseline.
        for builder in ("build_inventory.py", "build_priority_manifests.py"):
            built = subprocess.run([sys.executable, str(LIB / "tools" / builder)], cwd=ROOT, capture_output=True, text=True)
            check(f"prebuild_{builder}", built.returncode == 0, built.stderr[-300:])
        inventory_path = LIB / "completeness-inventory.json"
        inventory = load(inventory_path)
        rows = inventory["rows"]
        summary = load(LIB / "baseline-summary.json")
        check("inventory_210", len(rows) == 210, len(rows))
        check("unique_product_ids", len({r["product_id"] for r in rows}) == 210)
        check("catalog_counts", sum(r["catalog"] == "original_10" for r in rows) == 10 and sum(r["catalog"] == "fleet_200" for r in rows) == 200)
        required = {"product_id", "formal_name", "manufacturer", "model", "product_series", "product_page", "main_image_status", "other_images_count", "image_source", "ifu_status", "technical_manual_status", "datasheet_status", "regulatory_document_status", "attachment_status", "missing_content", "error_content", "last_verified_at"}
        check("required_inventory_fields", all(required <= set(r) for r in rows))
        fleet = [r for r in rows if r["catalog"] == "fleet_200"]
        check("fleet_unknowns_not_invented", all(r["manufacturer"] is None and r["model"] is None and r["ifu_status"] == "not_assessed_in_rollup" for r in fleet))
        with (LIB / "completeness-inventory.csv").open(encoding="utf-8") as f:
            csv_rows = list(csv.DictReader(f))
        check("csv_210", len(csv_rows) == 210, len(csv_rows))
        check("csv_json_id_alignment", {r["product_id"] for r in csv_rows} == {r["product_id"] for r in rows})

        identity_main = sum(r["main_image_status"] in ("official_image_found", "regulatory_image_found") for r in rows)
        identity_main += sum(r["catalog"] == "original_10" and r["main_image_status"] not in ("do_not_use_wrong_model_mx750", "pending_official_image") for r in rows)
        entries = sum(r["main_image_status"] in ("official_image_found", "regulatory_image_found", "needs_review") for r in rows) + 10
        multi = sum(r["catalog"] == "fleet_200" and r["main_image_status"] in ("official_image_found", "regulatory_image_found") and r["other_images_count"] >= 1 for r in rows) + 1
        check("summary_identity_main", summary["identity_verified_main_image_available"] == identity_main == 34, identity_main)
        check("summary_official_entries", summary["official_or_regulatory_image_entry_including_needs_review"] == entries == 49, entries)
        check("summary_multi_image", summary["multi_image_products_identity_verified"] == multi == 7, multi)
        check("summary_fleet_gaps", summary["fleet_needs_review"] == 14 and summary["fleet_no_official_image"] == 161)
        check("summary_document_bounds", summary["fleet_document_records_unassessed"] == 200 and summary["full_ifu_lower_bound_original_10"] == 6)
        check("rights_review_bound", summary["local_image_assets_rights_review_lower_bound"] == 62)

        paths = sorted((LIB / "products").glob("*.json"))
        check("three_priority_manifests", len(paths) == 3, [p.name for p in paths])
        manifests = {load(p)["product"]["slug"]: load(p) for p in paths}
        check("priority_slugs", set(manifests) == {"intellivue-mx850", "evita-v800", "farawave-31mm"})
        expected_docs = {"intellivue-mx850": 9, "evita-v800": 9, "farawave-31mm": 8}
        asset_required = {"asset_id", "product_id", "accurate_model", "manufacturer", "source_page_url", "direct_resource_url", "description_zh", "image_category", "related_parts", "applicable_product_version", "retrieved_at", "original_dimensions", "source_document", "licence_and_display_status", "verification_status", "file_sha256", "probe_history"}
        all_ids = []
        for slug, manifest in manifests.items():
            check(f"{slug}_eight_visual_assets", len(manifest["visual_assets"]) == 8, len(manifest["visual_assets"]))
            check(f"{slug}_document_count", len(manifest["documents"]) == expected_docs[slug])
            check(f"{slug}_asset_fields", all(asset_required <= set(a) for a in manifest["visual_assets"]))
            check(f"{slug}_identity_alignment", all(a["product_id"] == manifest["product"]["product_id"] for a in manifest["visual_assets"]))
            check(f"{slug}_no_new_binaries", manifest["statistics"]["new_local_images"] == 0 and manifest["statistics"]["new_local_pdfs"] == 0)
            all_ids += [a["asset_id"] for a in manifest["visual_assets"]]
            for a in manifest["visual_assets"]:
                digest = a["file_sha256"]
                check(f"{a['asset_id']}_hash_shape", digest is None or re.fullmatch(r"[0-9a-f]{64}", digest) is not None)
                dims = a["original_dimensions"]
                check(f"{a['asset_id']}_dimension_pair", (dims["width"] is None) == (dims["height"] is None))
                check(f"{a['asset_id']}_source_https", str(a["source_page_url"]).startswith("https://"))
                check(f"{a['asset_id']}_chinese_caption", bool(a["description_zh"].strip()))
        check("global_asset_id_uniqueness", len(all_ids) == len(set(all_ids)) == 24, len(all_ids))

        mx = manifests["intellivue-mx850"]
        wrong = [a for a in mx["visual_assets"] if a["verification_status"] == "wrong_model_confirmed_visually"]
        check("mx850_two_wrong_models", len(wrong) == 2 and all(a["licence_and_display_status"] == "do_not_use_wrong_model" for a in wrong))
        check("mx850_wrong_hashes", {a["file_sha256"] for a in wrong} == {"e5dc1dbe40479f575298266e402507b476569c83b86992f5e1c495bfb07a9a82", "010e080be12efa8afd5539cdf0e0a95f22220f1482d791f7a4e060396cfebfec"})
        correct = next(a for a in mx["visual_assets"] if a["asset_id"] == "VDL-MX850-IMG-003")
        check("mx850_correct_page_three", correct["source_document"]["physical_page"] == 3 and "MX850" in correct["description_zh"])

        ev = manifests["evita-v800"]
        docs = {d["document_id"]: d for d in ev["documents"]}
        check("evita_old_and_replacement", docs["EVITA-E03-OLD"]["display_status"] == "do_not_use_dead_link" and "EVITA-PI-100887" in docs)
        ev_pages = {x["physical_page"] for x in docs["EVITA-PI-100887"]["key_locators"]}
        check("evita_replacement_pages", {1, 5, 6} <= ev_pages, ev_pages)

        fa = manifests["farawave-31mm"]
        check("farawave_target_identity", "M004PF41M401" in fa["product"]["model"])
        check("farawave_companion_boundaries", any(a["image_category"] == "companion_generator" for a in fa["visual_assets"]) and any(a["image_category"] == "companion_sheath" for a in fa["visual_assets"]))
        check("farawave_ifu_and_ssed", any(a["source_document"]["figure_or_table"] == "Figure 1" for a in fa["visual_assets"]) and any(a["source_document"]["figure_or_table"] == "Table 1" for a in fa["visual_assets"]))
        patent = next(d for d in fa["documents"] if d["document_id"] == "WO2018201037A1")
        patent_text = patent["applicable_model_scope"] + patent["notes"]
        check("patent_not_product_proof", "不证明" in patent_text and "不得标为" in patent_text)

        allowed_ext = {".json", ".csv", ".md", ".py"}
        binaries = [str(p.relative_to(LIB)) for p in LIB.rglob("*") if p.is_file() and p.name != ".gitignore" and p.suffix.lower() not in allowed_ext]
        check("no_source_binaries_added", not binaries, binaries)
        all_text = "\n".join(p.read_text(encoding="utf-8") for p in LIB.rglob("*") if p.is_file() and p.suffix in allowed_ext)
        check("no_ai_product_image_claim", not re.search(r"AI[ -]?generated (?:product|medical device) image", all_text, re.I))
        check("no_false_rights_clearance", all(a["licence_and_display_status"] != "local_display_permitted" for m in manifests.values() for a in m["visual_assets"]))

        product_paths = sorted((LIB / "products").glob("*.json"))
        before = {p.name: sha(p) for p in product_paths}
        result = subprocess.run([sys.executable, str(LIB / "tools/build_priority_manifests.py")], cwd=ROOT, capture_output=True, text=True)
        after = {p.name: sha(p) for p in product_paths}
        check("priority_generator_reproducible", result.returncode == 0 and before == after, result.stderr[-200:])
        inv_before = sha(inventory_path)
        result2 = subprocess.run([sys.executable, str(LIB / "tools/build_inventory.py")], cwd=ROOT, capture_output=True, text=True)
        inv_after = load(inventory_path)["rows"]
        check("inventory_generator_reproducible_rows", result2.returncode == 0 and inv_after == rows, result2.stderr[-200:])
    except Exception as exc:
        check("verifier_exception", False, f"{type(exc).__name__}: {exc}")

    passed = sum(c["passed"] for c in checks)
    failed = len(checks) - passed
    report = {"schema": "medradar.visual-document-library.verifier-run.v1", "timestamp": datetime.now(timezone.utc).isoformat(), "command": "python3 verifier/vdl-v18/verify.py", "exit_code": 0 if failed == 0 else 1, "checks_total": len(checks), "checks_passed": passed, "checks_failed": failed, "checks": checks}
    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    with RUN_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(report, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in report.items() if k != "checks"}, ensure_ascii=False, indent=2))
    for c in checks:
        if not c["passed"]:
            print("FAIL", c["name"], c["detail"])
    return report["exit_code"]

if __name__ == "__main__":
    raise SystemExit(main())
