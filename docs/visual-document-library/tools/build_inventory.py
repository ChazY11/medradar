#!/usr/bin/env python3
"""Build the MedRadar visual/document completeness baseline.

Reads only existing repository roll-ups. Unknown fields stay null; this script
never infers manufacturers, models, IFU coverage or licence clearance from a
product title or regulatory identifier.
"""
from __future__ import annotations

import csv
import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "docs/visual-document-library"
FLEET = ROOT / "docs/flagship-fleet/MEDIA-INDEX.json"
PORTFOLIO = ROOT / "docs/data/flagship/PORTFOLIO.json"
IMAGES = ROOT / "docs/data/flagship/FLAGSHIP-002.real-product-images-v1.json"
REVIEWED_AT = "2026-12-23"

SLUGS = {
    "FARAWAVE-01": "farawave-31mm", "02-MICRA-AV2": "micra-av2",
    "03-TRICLIP-G4": "triclip-g4", "04-EVOQUE": "evoque",
    "05-VOLUSON-SIGNATURE-20": "voluson-signature-20",
    "06-INTELLIVUE-MX850": "intellivue-mx850", "07-EVITA-V800": "evita-v800",
    "08-HUGO-RAS": "hugo-ras", "09-HARMONIC-1100": "harmonic-1100",
    "10-MASIMO-ROOT": "masimo-root",
}
IDENTITY = {
    "FARAWAVE-01": ("Boston Scientific", "M004PF41M401", "FARAWAVE 1.0 31 mm"),
    "02-MICRA-AV2": ("Medtronic", "MC2AVR1", "Micra AV2"),
    "03-TRICLIP-G4": ("Abbott", "TCDS0301 family", "TriClip G4"),
    "04-EVOQUE": ("Edwards Lifesciences", "9850EV44US/48US/52US/56US; 9850TDSUS", "EVOQUE"),
    "05-VOLUSON-SIGNATURE-20": ("GE HealthCare", "Signature 20 / BT27 separated", "Voluson Signature"),
    "06-INTELLIVUE-MX850": ("Philips", "866470", "IntelliVue MX850"),
    "07-EVITA-V800": ("Dräger", "8422500", "Evita V800"),
    "08-HUGO-RAS": ("Medtronic", "MRASC0001/0002/0003", "Hugo RAS"),
    "09-HARMONIC-1100": ("Ethicon", "HAR1120/HAR1136", "HARMONIC 1100"),
    "10-MASIMO-ROOT": ("Masimo", "9515/9695/9904/9905", "Root"),
}
# These are baseline document states, not claims that files are locally mirrored.
DOCS = {
    "FARAWAVE-01": ("available_fda_p230030c", "available_fda_p230030b", "available_official_brochure", "available_pma_and_recall"),
    "02-MICRA-AV2": ("not_verified", "official_spec_sheet_link", "available_official_spec_sheet", "pma_p150033"),
    "03-TRICLIP-G4": ("available_fda_p230007c", "available_fda_p230007b", "pending", "available_pma_and_recall"),
    "04-EVOQUE": ("available_official_eifu", "available_official_tech_sheet", "available_official_tech_sheet", "available_pma_and_recall"),
    "05-VOLUSON-SIGNATURE-20": ("snippet_only_full_ifu_pending", "pending", "official_brochure_link", "available_510k"),
    "06-INTELLIVUE-MX850": ("quick_guide_only_full_ifu_pending", "official_brochure_release_r", "official_product_page_and_brochure", "available_510k_recall_fsn"),
    "07-EVITA-V800": ("official_sw1n_link_and_public_sw3_1n_mirror", "official_product_information_replacement_found", "available_official_product_information", "available_510k_and_recall"),
    "08-HUGO-RAS": ("official_user_guide_link", "pending", "pending", "available_510k"),
    "09-HARMONIC-1100": ("public_mirror_unverified", "available_k254196_summary", "official_product_page", "available_510k"),
    "10-MASIMO-ROOT": ("available_official_operator_manual", "available_official_operator_manual", "available_official_operator_manual", "available_510k"),
}
OTHER_IMAGES = {"FARAWAVE-01": 4, "04-EVOQUE": 1, "06-INTELLIVUE-MX850": 3}
ERRORS = {
    "06-INTELLIVUE-MX850": [
        "P0: two registered MX850 main-image URLs visibly show MX750 on the device; do not use for MX850.",
        "K210906 pages=15 and page locators require recheck against the physical PDF; web-readable structure contains clearance, indications and a 10-page summary.",
    ],
    "07-EVITA-V800": [
        "E03 old technical-data URL is recorded as HTTP 404; replacement official product-information PDF found in this research round.",
        "Existing direct image probe returned HTTP 403 on 2026-12-23; existing local mirror is not proof of redistribution permission.",
    ],
    "03-TRICLIP-G4": ["Image registry wired_in=[] conflicts with current flagship_pages.py card mapping; registry is stale."],
    "10-MASIMO-ROOT": ["Image registry wired_in=[] conflicts with current flagship_pages.py card mapping; registry is stale."],
}

FIELDS = [
    "product_id", "catalog", "formal_name", "manufacturer", "model", "product_series",
    "product_page", "main_image_status", "other_images_count", "image_source",
    "ifu_status", "technical_manual_status", "datasheet_status", "regulatory_document_status",
    "attachment_status", "missing_content", "error_content", "last_verified_at", "notes",
]

def dump_json(path: Path, value) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    fleet = json.loads(FLEET.read_text(encoding="utf-8"))
    portfolio = json.loads(PORTFOLIO.read_text(encoding="utf-8"))
    registry = json.loads(IMAGES.read_text(encoding="utf-8"))
    image_by_id = {r["product_id"]: r for r in registry["products"]}
    rows = []

    for item in portfolio["rows"]:
        fid = item["file"]
        manufacturer, model, series = IDENTITY[fid]
        image = image_by_id.get(fid, {})
        assets = image.get("assets") or []
        main_status = image.get("status") or "pending_official_image"
        if fid == "06-INTELLIVUE-MX850":
            main_status = "do_not_use_wrong_model_mx750"
        elif assets:
            main_status = assets[0].get("status") or main_status
        ifu, tech, sheet, regulatory = DOCS[fid]
        errors = list(ERRORS.get(fid, []))
        if assets and any(a.get("local_path") for a in assets):
            errors.append("Local manufacturer/document image mirrors require an explicit redistribution-rights record; public accessibility alone is not clearance.")
        missing = []
        if main_status in ("pending_official_image", "do_not_use_wrong_model_mx750"):
            missing.append("identity_verified_main_image")
        for label, value in (("full_ifu", ifu), ("technical_manual", tech), ("datasheet", sheet)):
            if any(token in value for token in ("pending", "not_verified", "snippet_only", "quick_guide_only")):
                missing.append(label)
        rows.append({
            "product_id": item["product_id"], "catalog": "original_10",
            "formal_name": item["title_zh"], "manufacturer": manufacturer, "model": model,
            "product_series": series, "product_page": "/flagship/" + SLUGS[fid],
            "main_image_status": main_status, "other_images_count": OTHER_IMAGES.get(fid, 0),
            "image_source": image.get("official_source_page") or f"docs/data/flagship/{fid}.media-index.json",
            "ifu_status": ifu, "technical_manual_status": tech, "datasheet_status": sheet,
            "regulatory_document_status": regulatory,
            "attachment_status": f"registered_assets={len(assets)}; local_assets={sum(bool(a.get('local_path')) for a in assets)}",
            "missing_content": missing, "error_content": errors,
            "last_verified_at": REVIEWED_AT,
            "notes": item.get("status") or "",
        })

    for item in fleet["rows"]:
        status = item["status"]
        missing = [] if status in ("official_image_found", "regulatory_image_found") else ["identity_verified_main_image"]
        errors = [item["notes"]] if status == "needs_review" else []
        rows.append({
            "product_id": item["slug"], "catalog": "fleet_200", "formal_name": item["product_name"],
            "manufacturer": None, "model": None, "product_series": None,
            "product_page": "/flagship/" + item["slug"], "main_image_status": status,
            "other_images_count": max(int(item.get("image_count") or 0) - 1, 0),
            "image_source": item["manifest"],
            "ifu_status": "not_assessed_in_rollup", "technical_manual_status": "not_assessed_in_rollup",
            "datasheet_status": "not_assessed_in_rollup", "regulatory_document_status": "k_number_recorded_original_pdf_not_assessed",
            "attachment_status": f"registered_images={item.get('image_count') or 0}",
            "missing_content": missing + ["ifu_audit", "technical_manual_audit", "datasheet_audit"],
            "error_content": errors, "last_verified_at": fleet["generated_at"],
            "notes": f"k_number={item['k_number']}; {item.get('notes') or ''}",
        })

    assert len(rows) == 210, len(rows)
    assert len({r["product_id"] for r in rows}) == 210
    OUT.mkdir(parents=True, exist_ok=True)
    dump_json(OUT / "completeness-inventory.json", {
        "schema": "medradar.visual-document-library.completeness.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope_note": "210 catalogue records = original_10 + fleet_200. This is not a deduplicated count of unique physical devices. Fleet document fields are explicitly unassessed, not absent.",
        "rows": rows,
    })
    with (OUT / "completeness-inventory.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for k, v in row.items()})

    fleet_status = Counter(r["main_image_status"] for r in rows if r["catalog"] == "fleet_200")
    identity_main = sum(r["main_image_status"] in ("official_image_found", "regulatory_image_found") for r in rows)
    identity_main += sum(r["catalog"] == "original_10" and r["main_image_status"] != "do_not_use_wrong_model_mx750" and r["main_image_status"] != "pending_official_image" for r in rows)
    official_entry = sum(r["main_image_status"] in ("official_image_found", "regulatory_image_found", "needs_review") for r in rows)
    official_entry += sum(r["catalog"] == "original_10" for r in rows)
    multiview = sum(r["catalog"] == "fleet_200" and r["main_image_status"] in ("official_image_found", "regulatory_image_found") and r["other_images_count"] >= 1 for r in rows)
    multiview += 1  # FARAWAVE: multiple real product/component images in the baseline.
    summary = {
        "schema": "medradar.visual-document-library.summary.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "products": len(rows),
        "original_10": 10, "fleet_200": 200,
        "identity_verified_main_image_available": identity_main,
        "official_or_regulatory_image_entry_including_needs_review": official_entry,
        "multi_image_products_identity_verified": multiview,
        "full_ifu_lower_bound_original_10": 6,
        "datasheet_lower_bound_original_10": 8,
        "regulatory_original_documents_lower_bound_original_10": 10,
        "fleet_document_records_unassessed": 200,
        "confirmed_image_identity_errors": 2,
        "confirmed_dead_links_from_existing_audit": 2,
        "local_image_assets_rights_review_lower_bound": 62,
        "fleet_needs_review": fleet_status["needs_review"],
        "fleet_no_official_image": fleet_status["no_official_image"],
        "rights_clearance": "No manufacturer-image asset is counted as redistribution-cleared merely because it is public or locally mirrored.",
        "important_boundary": "Document totals are lower bounds for the original ten plus 200 explicitly unassessed fleet records; they are not portfolio-wide absence claims.",
    }
    dump_json(OUT / "baseline-summary.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
