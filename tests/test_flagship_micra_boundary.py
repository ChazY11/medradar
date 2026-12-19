# -*- coding: utf-8 -*-
import json
from medradar.radar import flagship_pages as F

def test_micra_research_package_boundary_keeps_product_gated():
    p = F._data_dir() / "02-MICRA-AV2.research-package-v1.json"
    pkg = json.loads(p.read_text(encoding="utf-8"))
    ce = pkg.get("clinical_evidence") or {}
    legacy = str(ce.get("legacy") or "")
    av2 = str(ce.get("av2_specific") or "")
    assert "not AV2-specific" in legacy
    assert "No completed AV2-specific large randomized trial" in av2
    assert "Do not attribute legacy P150033B outcomes to AV2" in av2
    ok, missing = F._quality_gate(F._load("02-MICRA-AV2"))
    assert not ok and missing
