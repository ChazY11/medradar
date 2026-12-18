#!/usr/bin/env python3
from __future__ import annotations
import json, re, sys
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "research/us-medtech-001-d"
REPORTS = WORK / "reports"
SOURCES = WORK / "sources"
INDEX = WORK / "index"
RUNS = ROOT / "verifier/runs"
EXPECTED = {
    "R01": "Voluson", "R02": "LOGIQ", "R03": "SIGNA", "R04": "光子计数",
    "R05": "Butterfly", "R06": "Hologic", "R07": "Alinity", "R08": "Beckman",
    "R09": "影像人工智能", "R10": "精准诊断",
}
results = []
def check(name, ok, detail=""):
    results.append({"check": name, "ok": bool(ok), "detail": str(detail)})

md_files = sorted(REPORTS.glob("R*.md"))
pdf_files = sorted(REPORTS.glob("R*.pdf"))
check("10 Markdown reports", len(md_files) == 10, len(md_files))
check("10 PDF reports", len(pdf_files) == 10, len(pdf_files))
all_source_ids = set()
medradar_citations = 0
for rid, keyword in EXPECTED.items():
    md = REPORTS / f"{rid}.md"
    pdf = REPORTS / f"{rid}.pdf"
    src = SOURCES / f"{rid}.sources.jsonl"
    check(f"{rid} files", md.is_file() and pdf.is_file() and src.is_file())
    if not md.is_file():
        continue
    text = md.read_text(encoding="utf-8")
    nonspace = len(re.sub(r"\s+", "", text))
    links = re.findall(r"\[[^\]]+\]\(https?://[^)]+\)", text)
    figures = re.findall(r"!\[[^\]]*\]\([^)]+\)", text)
    check(f"{rid} topic", keyword.lower() in text.lower(), keyword)
    check(f"{rid} substance", nonspace >= 6000, nonspace)
    check(f"{rid} inline citations", len(links) >= 12, len(links))
    check(f"{rid} figures", len(figures) >= 2, len(figures))
    check(f"{rid} no placeholders", not re.search(r"\[(TARGET|DATE|COUNT)\]|TODO|待补充|虚构", text, re.I))
    for heading in ("执行摘要", "证据", "科曼", "缺口"):
        check(f"{rid} section {heading}", heading in text)
    medradar_citations += text.count("medradar.icu")
    records = []
    if src.is_file():
        for n, line in enumerate(src.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                records.append(item)
                required = {"source_id","title","url","publisher","accessed_at","origin","evidence_type","supports"}
                check(f"{rid} source line {n} schema", required <= set(item))
                check(f"{rid} source line {n} URL", re.match(r"^https?://", str(item.get("url",""))))
                check(f"{rid} source line {n} origin", item.get("origin") in {"medradar","external"})
                all_source_ids.add(item.get("source_id"))
            except Exception as exc:
                check(f"{rid} source line {n} JSON", False, exc)
    check(f"{rid} structured sources", len(records) >= 12, len(records))
    check(f"{rid} source diversity", len({r.get('evidence_type') for r in records}) >= 2)
    if pdf.is_file():
        check(f"{rid} PDF nontrivial", pdf.stat().st_size > 100_000, pdf.stat().st_size)

snapshot = SOURCES / "medradar-production-snapshot.json"
check("MedRadar production snapshot", snapshot.is_file())
if snapshot.is_file():
    try:
        data = json.loads(snapshot.read_text(encoding="utf-8"))
        check("MedRadar snapshot queries", len(data.get("queries", [])) >= 10, len(data.get("queries", [])))
        check("MedRadar snapshot hits", len(data.get("records", [])) >= 2, len(data.get("records", [])))
    except Exception as exc:
        check("MedRadar snapshot JSON", False, exc)
check("MedRadar cited in reports", medradar_citations >= 10, medradar_citations)

idx = INDEX / "research_index.json"
check("Research index", idx.is_file())
if idx.is_file():
    try:
        data = json.loads(idx.read_text(encoding="utf-8"))
        check("Research index schema", data.get("schema") == "medradar.research-index.v1")
        check("Research index entries", len(data.get("reports", [])) == 10)
    except Exception as exc:
        check("Research index JSON", False, exc)
records_path = INDEX / "research_records.jsonl"
check("MedRadar adapter records", records_path.is_file())
if records_path.is_file():
    rows = [json.loads(x) for x in records_path.read_text(encoding="utf-8").splitlines() if x.strip()]
    check("MedRadar adapter count", len(rows) == 10, len(rows))
    required = {"subject","title","kind","generated_at","sections","facts_count","gaps_count","evidence_count"}
    check("MedRadar adapter fields", all(required <= set(r) for r in rows))
check("Reusable automation", (WORK / "tools/collect_evidence.py").is_file())
check("Automation documentation", (WORK / "tools/README.md").is_file())
qa = list((WORK / "qa").glob("R*/contact-sheet.png")) if (WORK / "qa").exists() else []
check("PDF contact sheets", len(qa) == 10, len(qa))

summary = {"version":"v2", "timestamp":datetime.now(timezone.utc).isoformat(),
           "passed":sum(r["ok"] for r in results), "failed":sum(not r["ok"] for r in results),
           "checks":results}
RUNS.mkdir(parents=True, exist_ok=True)
out = RUNS / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
out.write_text(json.dumps({"command":"python3 verifier/v2/verify.py", **summary}, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({"run":str(out), "passed":summary["passed"], "failed":summary["failed"]}, ensure_ascii=False))
for r in results:
    if not r["ok"]:
        print("FAIL", r["check"], r["detail"])
sys.exit(1 if summary["failed"] else 0)
