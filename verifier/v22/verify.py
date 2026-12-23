#!/usr/bin/env python3
"""Accept SURGICAL FLAGSHIP RESEARCH 001 without claiming production integration."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "docs" / "data" / "surgical-flagships"
DOCS = ROOT / "docs" / "surgical-flagships"
EXPECTED = {
    "ethicon-gen11": "SURG-GEN11-001",
    "sonicision-7": "SURG-SONICISION7-001",
    "echelon-3000": "SURG-ECHELON3000-001",
    "valleylab-ls10": "SURG-LS10-001",
    "erbe-vio-3": "SURG-VIO3-001",
    "applied-voyant": "SURG-VOYANT-001",
    "valleylab-ft10": "SURG-FT10-001",
    "forcetriad": "SURG-TRIAD-001",
    "erbe-vio-3n": "SURG-VIO3N-001",
    "sonopet-iq": "SURG-SONOPETIQ-001",
}
PARAM_FIELDS = {
    "claim_id", "parameter_name_zh", "parameter_name_en", "value", "unit",
    "applies_to", "conditions", "source_id", "source_url", "source_name",
    "source_type", "document_version", "publication_date", "page_or_table",
    "original_excerpt", "verification_status", "evidence_grade",
    "engineering_relevance",
}
TOP_FIELDS = {
    "schema", "generated_at", "product_id", "slug", "title_zh", "title_en",
    "identity", "regulatory", "system_components", "key_parameters",
    "technology_principle", "workflow", "generation_evolution",
    "compatible_consumables", "commercial_model", "literature",
    "clinical_trials", "premarket_verification", "postmarket", "competitors",
    "patent_candidates", "public_price_leads", "media_sources", "rd_questions",
    "unknowns", "conflicts", "sources", "coverage_matrix",
}
errors: list[str] = []
metrics: dict[str, object] = {}


def require(condition: bool, message: str) -> None:
    if not condition:
        errors.append(message)


def load(slug: str) -> dict:
    path = DATA / f"{slug}.json"
    require(path.is_file(), f"missing {path.relative_to(ROOT)}")
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        errors.append(f"invalid JSON {slug}: {exc}")
        return {}


products = {slug: load(slug) for slug in EXPECTED}
metrics["products"] = len([p for p in products.values() if p])
metrics["parameters"] = 0
metrics["sources"] = 0
for slug, product in products.items():
    if not product:
        continue
    require(product.get("schema") == "medradar.surgical-flagship.research.v1", f"{slug}: schema")
    require(product.get("slug") == slug, f"{slug}: slug mismatch")
    require(product.get("product_id") == EXPECTED[slug], f"{slug}: product_id")
    missing = TOP_FIELDS - set(product)
    require(not missing, f"{slug}: missing top fields {sorted(missing)}")
    sources = product.get("sources", [])
    source_ids = [s.get("id") for s in sources]
    require(len(source_ids) == len(set(source_ids)), f"{slug}: duplicate source ids")
    require(all(s.get("url", "").startswith("https://") for s in sources), f"{slug}: non-HTTPS source")
    source_map = {s.get("id"): s for s in sources}
    metrics["sources"] += len(sources)
    params = product.get("key_parameters", [])
    require(len(params) >= 8, f"{slug}: fewer than 8 evidenced parameters")
    metrics["parameters"] += len(params)
    claim_ids = []
    for param in params:
        missing_param = PARAM_FIELDS - set(param)
        require(not missing_param, f"{slug}: {param.get('claim_id')} missing {sorted(missing_param)}")
        claim_ids.append(param.get("claim_id"))
        sid = param.get("source_id")
        require(sid in source_map, f"{slug}: {param.get('claim_id')} unknown source {sid}")
        if sid in source_map:
            require(param.get("source_url") == source_map[sid].get("url"), f"{slug}: {param.get('claim_id')} source URL mismatch")
        require(param.get("verification_status") in {"verified", "vendor_verified", "limited", "unverified"}, f"{slug}: bad verification status")
        require(param.get("evidence_grade") in {"A", "B", "C"}, f"{slug}: bad evidence grade")
        require(param.get("original_excerpt") not in {None, "", "[TARGET]"}, f"{slug}: empty excerpt")
    require(len(claim_ids) == len(set(claim_ids)), f"{slug}: duplicate claim ids")
    report = DOCS / slug / "README.md"
    require(report.is_file(), f"{slug}: missing Chinese report")
    if report.is_file():
        text = report.read_text(encoding="utf-8")
        require(len(text) >= 3000, f"{slug}: report too short")
        require("未公开" in text or "缺口" in text, f"{slug}: missing limitations")
        require("来源" in text, f"{slug}: missing sources")
    serialized = json.dumps(product, ensure_ascii=False)
    require(not re.search(r"\[(TARGET|DATE|COUNT)\]", serialized), f"{slug}: unresolved placeholder")

# Product-specific identity and boundary gates.
gen11 = products["ethicon-gen11"]
if gen11:
    text = json.dumps(gen11, ensure_ascii=False)
    for token in ("K101990", "K200841", "20705036013959", "2018-1", "HARMONIC", "ENSEAL"):
        require(token in text, f"GEN11 missing {token}")
    require("算法未公开" in text or "专有算法" in text, "GEN11 missing algorithm boundary")

sonic = products["sonicision-7"]
if sonic:
    text = json.dumps(sonic, ensure_ascii=False)
    for token in ("K212301", "SCD7A13", "SCD7A26", "SCD7A39", "SCD7A48", "56.0", "7.2", "21"):
        require(token in text, f"Sonicision missing {token}")
    require("最小模式" in text and "最大模式" in text, "Sonicision missing mode-specific vessel limits")
    require("SCGAA" in text and "SCG7AA" in text and "SCG7AB" in text, "Sonicision recall/model boundary")
    require("动物" in text, "Sonicision chronic study must be identified as animal evidence")

echelon = products["echelon-3000"]
if echelon:
    text = json.dumps(echelon, ensure_ascii=False)
    for token in ("K213633", "K241629", "ECH45C", "ECH45S", "ECH45L", "ECH60C", "ECH60S", "ECH60L", "NCT05519215", "244"):
        require(token in text, f"Echelon missing {token}")
    trials = echelon.get("clinical_trials", [])
    require(any(t.get("nct") == "NCT05519215" and t.get("has_results") is False for t in trials), "Echelon trial results boundary")
    require("员工" in text, "Echelon manufacturer-authored paper conflict missing")
    for param in echelon.get("key_parameters", []):
        require("3D" not in str(param.get("value", "")), "Echelon 4000 3D staple leaked into 3000 parameters")

ls10 = products["valleylab-ls10"]
if ls10:
    text = json.dumps(ls10, ensure_ascii=False)
    for token in ("K143654", "10884521780583", "10884521512801", "270", "20,000", "180", "64"):
        require(token in text, f"LS10 missing {token}")
    require("5 个 seal failure" in text or "5 个失败" in text or "5 个 seal" in text or "5 个" in text, "LS10 must retain seal-failure cases")
    require("64 美元" in text, "LS10 cost lead must remain source-specific")

vio3 = products["erbe-vio-3"]
if vio3:
    text = json.dumps(vio3, ensure_ascii=False)
    for token in ("K190823", "K251108", "04050147015685", "04050147023741", "25 million", "0.1–8", "99.998"):
        require(token in text, f"VIO3 missing {token}")
    require("不是每种模式均输出 400 W" in text or "不是所有模式" in text, "VIO3 must not equate class with per-mode output")
    require("未检出" in text, "VIO3 openFDA UDI not-found boundary missing")

voyant = products["applied-voyant"]
if voyant:
    text = json.dumps(voyant, ensure_ascii=False)
    for token in ("K252412", "K222284", "K202818", "K252740", "00607915146467", "EB212", "EB213", "EB214", "EB240", "EB230"):
        require(token in text, f"Voyant missing {token}")
    require("软件脚本内置于器械" in text or "软件脚本" in text, "Voyant device-key/software boundary missing")
    require("无网络连接" in text, "Voyant offline generator boundary missing")
    require("不是当前 EB240" in text, "Voyant historical recall scope missing")
    require("隐形眼镜" in text, "Voyant unrelated contact-lens recall exclusion missing")

ft10 = products["valleylab-ft10"]
if ft10:
    text = json.dumps(ft10, ensure_ascii=False)
    for token in ("K151649", "K241085", "10884521516328", "10884521548350", "434,000", "5.0", "4.0.4", "47,901"):
        require(token in text, f"FT10 missing {token}")
    require("FXGEN" in text and "LSGEN" in text, "FT10 variant labels missing")
    require("在役软件版本" in text, "FT10 field software-version boundary missing")

triad = products["forcetriad"]
if triad:
    text = json.dumps(triad, ensure_ascii=False)
    for token in ("K110268", "3,333", "375", "3.30", "13.6", "10884521129498", "10884524001531", "10884521133310"):
        require(token in text, f"ForceTriad missing {token}")
    require("不是所有 LigaSure 模式" in text or "不是所有" in text, "ForceTriad 375W scope missing")

vio3n = products["erbe-vio-3n"]
if vio3n:
    text = json.dumps(vio3n, ensure_ascii=False)
    for token in ("K251108", "04050147023741", "Fire", "Water", "Metal", "Timber", "Stone", "endoCUT U", "50840905"):
        require(token in text, f"VIO3N missing {token}")
    require("未检出" in text, "VIO3N UDI not-found boundary missing")
    require("无法确定原因" in text or "不能推算总体风险" in text, "VIO3N single-case boundary missing")

sonopet = products["sonopet-iq"]
if sonopet:
    text = json.dumps(sonopet, ensure_ascii=False)
    for token in ("K190070", "25 kHz", "75.5", "十六（16）", "Irrigation Suction Cassette", "K262244", "25.4", "K243930", "07613327364675", "07613327298611", "07613327298635"):
        require(token in text, f"Sonopet missing {token}")
    require("UDI" in text and "完整兼容矩阵" in text, "Sonopet UDI/compatibility boundary missing")
    require("故障率" in text, "Sonopet postmarket rate boundary missing")
    require("采购价" in text and "未公开" in text, "Sonopet commercial/disclosure gaps missing")
    require("£402,247" in text and "不能反推" in text, "Sonopet bundle-price boundary missing")
    require("不写成当前 K190070 召回" in text or "未形成当前 K190070 召回证据" in text, "Sonopet recall-generation boundary missing")

queue = DOCS / "QUEUE.md"
require(queue.is_file(), "missing QUEUE.md")
if queue.is_file():
    text = queue.read_text(encoding="utf-8")
    for heading in ("已完成", "待研究", "资料缺口", "下一批", "有效来源", "提交状态", "质量指标"):
        require(heading in text, f"queue missing {heading}")

print(json.dumps({"verifier": "v22", "metrics": metrics, "errors": errors}, ensure_ascii=False, indent=2))
sys.exit(1 if errors else 0)
