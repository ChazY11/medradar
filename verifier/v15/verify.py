#!/usr/bin/env python3
"""US MEDTECH DEEP RESEARCH 001-E delivery verifier.
Checks final artifacts only; it does not treat plans or evidence inventories as reports.
"""
from __future__ import annotations
import csv, json, re, subprocess, sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "research/us-medtech-001-e"
REPORTS = [
    "01_ma_capital_flows", "02_abbott_dexcom_cgm", "03_boston_scientific_portfolio",
    "04_jnj_robotic_digital_surgery", "05_gehc_post_spinoff_strategy", "06_bd_platform_moat",
    "07_ai_investment_to_fda", "08_patents_talent_migration", "09_next_generation_platforms",
    "10_china_rd_priorities",
]
REQUIRED = ["report.md", "report.pdf", "sources.csv", "key_data.csv", "signals.csv", "metadata.json"]
SOURCE_FIELDS = {"source_id", "title", "publisher", "published_at", "accessed_at", "url", "source_type"}
SIGNAL_FIELDS = {"signal_id", "signal", "leading_indicator", "source_url", "monitoring_frequency", "falsification_condition"}
META_FIELDS = {"project", "report_id", "title", "as_of", "companies", "technology_domains", "evidence_cutoff", "confidence", "source_files"}

checks: list[tuple[str, bool, str]] = []
def check(name: str, ok: bool, detail: str = "") -> None:
    checks.append((name, bool(ok), detail))

def rows(path: Path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return set(reader.fieldnames or []), list(reader)

for slug in REPORTS:
    folder = BASE / "reports" / slug
    for name in REQUIRED:
        check(f"{slug}/{name}:exists", (folder / name).is_file() and (folder / name).stat().st_size > 20)
    md = folder / "report.md"
    if md.is_file():
        text = md.read_text(encoding="utf-8")
        han = len(re.findall(r"[\u4e00-\u9fff]", text))
        links = re.findall(r"\[[^\]]+\]\(https?://[^)]+\)", text)
        check(f"{slug}:chinese_depth", han >= 6000, f"han_chars={han};min=6000")
        check(f"{slug}:inline_sources", len(links) >= 12, f"inline_links={len(links)};min=12")
        check(f"{slug}:decision_sections", all(x in text for x in ["执行摘要", "反面证据", "置信", "监测信号", "中国企业"]))
        check(f"{slug}:no_placeholders", not re.search(r"\[(TARGET|DATE|COUNT)\]|待补充|TBD|TODO", text, re.I))
    src = folder / "sources.csv"
    if src.is_file():
        fields, data = rows(src)
        urls = {r.get("url", "") for r in data if r.get("url", "").startswith("http")}
        check(f"{slug}:source_schema", SOURCE_FIELDS <= fields, f"missing={sorted(SOURCE_FIELDS-fields)}")
        check(f"{slug}:source_count", len(data) >= 12 and len(urls) >= 12, f"rows={len(data)};unique_urls={len(urls)}")
    sig = folder / "signals.csv"
    if sig.is_file():
        fields, data = rows(sig)
        check(f"{slug}:signal_schema", SIGNAL_FIELDS <= fields, f"missing={sorted(SIGNAL_FIELDS-fields)}")
        check(f"{slug}:signal_count", len(data) >= 5, f"rows={len(data)};min=5")
    dat = folder / "key_data.csv"
    if dat.is_file():
        fields, data = rows(dat)
        check(f"{slug}:key_data", len(fields) >= 3 and len(data) >= 5, f"columns={len(fields)};rows={len(data)}")
    meta = folder / "metadata.json"
    if meta.is_file():
        try:
            obj = json.loads(meta.read_text(encoding="utf-8"))
            check(f"{slug}:metadata_schema", META_FIELDS <= set(obj), f"missing={sorted(META_FIELDS-set(obj))}")
            check(f"{slug}:metadata_identity", obj.get("project") == "US-MEDTECH-001-E" and obj.get("report_id") == slug)
        except Exception as exc:
            check(f"{slug}:metadata_json", False, str(exc))
    pdf = folder / "report.pdf"
    if pdf.is_file():
        check(f"{slug}:pdf_magic", pdf.read_bytes()[:5] == b"%PDF-")
        try:
            from pypdf import PdfReader
            pages = len(PdfReader(str(pdf)).pages)
            check(f"{slug}:pdf_pages", pages >= 6, f"pages={pages};min=6")
        except Exception as exc:
            check(f"{slug}:pdf_readable", False, str(exc))

check("manifest:exists", (BASE / "index/manifest.json").is_file())
check("delivery_readme:exists", (BASE / "README.md").is_file())
passed = sum(ok for _, ok, _ in checks)
failed = len(checks) - passed
result = {
    "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    "command": "python3 verifier/v15/verify.py",
    "project": "US-MEDTECH-001-E",
    "passed": passed,
    "failed": failed,
    "exit_code": 0 if failed == 0 else 1,
    "failures": [{"check": n, "detail": d} for n, ok, d in checks if not ok],
}
run_dir = ROOT / "verifier/runs"
run_dir.mkdir(parents=True, exist_ok=True)
stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
(run_dir / f"us-medtech-001-e-v15-{stamp}.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
with (run_dir / "us-medtech-001-e-v15.log").open("a", encoding="utf-8") as f:
    f.write(json.dumps(result, ensure_ascii=False) + "\n")
print(json.dumps({k: v for k, v in result.items() if k != "failures"}, ensure_ascii=False, indent=2))
for item in result["failures"][:40]:
    print("FAIL", item["check"], item["detail"])
if len(result["failures"]) > 40:
    print(f"... {len(result['failures'])-40} additional failures")
sys.exit(result["exit_code"])
