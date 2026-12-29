#!/usr/bin/env python3
"""Validate and canonicalize the editable priority product manifests.

The three JSON files are the research source of truth. This builder deliberately
contains no duplicate product data: future agents edit the manifests, then run
this script to restore deterministic formatting and derived statistics.
"""
from __future__ import annotations
import json
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "products"
EXPECTED = {"intellivue-mx850": 9, "evita-v800": 9, "farawave-31mm": 8}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    seen = set()
    for slug, document_count in EXPECTED.items():
        path = OUT / f"{slug}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        if data["product"]["slug"] != slug:
            raise ValueError(f"slug mismatch: {path}")
        assets = data["visual_assets"]
        if len(assets) != 8 or len(data["documents"]) != document_count:
            raise ValueError(f"asset/document count mismatch: {path}")
        for asset in assets:
            if asset["asset_id"] in seen:
                raise ValueError(f"duplicate asset_id: {asset['asset_id']}")
            seen.add(asset["asset_id"])
            if asset["product_id"] != data["product"]["product_id"]:
                raise ValueError(f"product identity mismatch: {asset['asset_id']}")
        data["statistics"] = {
            "visual_asset_entries": len(assets),
            "document_entries": len(data["documents"]),
            "wrong_model_entries": sum(a["verification_status"] == "wrong_model_confirmed_visually" for a in assets),
            "new_local_images": 0,
            "new_local_pdfs": 0,
        }
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(path.name, data["statistics"])
    if len(seen) != 24:
        raise ValueError(f"expected 24 unique assets, got {len(seen)}")

if __name__ == "__main__":
    main()
