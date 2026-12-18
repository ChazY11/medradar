#!/usr/bin/env python3
"""SHOWCASE-001 independent-audit delivery verifier; does not grade product quality."""
from __future__ import annotations

import base64
import datetime as dt
import json
from pathlib import Path
import py_compile
import re
import sys

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs/showcase-001/INDEPENDENT-QA.md"
SCRIPT = ROOT / "tests/showcase001/browser_regression.py"
RESULTS = ROOT / "docs/showcase-001/evidence/browser-results.json"
RUN_LOG = ROOT / "verifier/runs/showcase-001-independent-v16.log"
QUERIES = ["美敦力", "美敦力 吻合器", "美敦力 超声刀", "强生 吻合器", "强生 超声刀", "迈瑞 监护仪", "飞利浦 监护仪", "GE 超声", "Medtronic", "Johnson & Johnson", "Ethicon", "Harmonic", "LigaSure", "Voluson", "Infinity", "K213799", "P200029"]
WIDTHS = [320, 375, 390, 393, 430, 768, 1440]


def main() -> int:
    checks: list[dict[str, object]] = []

    def check(name: str, ok: bool, detail: object = "") -> None:
        checks.append({"name": name, "passed": bool(ok), "detail": detail})

    text = REPORT.read_text(encoding="utf-8") if REPORT.is_file() else ""
    check("report_exists", REPORT.is_file(), str(REPORT.relative_to(ROOT)))
    check("browser_script_exists", SCRIPT.is_file(), str(SCRIPT.relative_to(ROOT)))
    check("results_exist", RESULTS.is_file(), str(RESULTS.relative_to(ROOT)))
    if SCRIPT.is_file():
        try:
            py_compile.compile(str(SCRIPT), doraise=True)
            check("browser_script_compiles", True)
        except Exception as exc:  # audit gate must preserve syntax failure
            check("browser_script_compiles", False, str(exc))
    for marker in ["2026-12-23", "生产", "main", "五类访客", "入口审计", "功能验收", "真实搜索", "移动端", "已实际复现", "源码确认", "待运行验证", "工具环境受限", "是否适合现场演示", "是否可以让访客自由使用", "绝对不能用于演示", "已经验证可靠", "损害产品可信度", "尚未获得验证", "Issue", "PR"]:
        check(f"report_marker:{marker}", marker in text)
    verdicts = re.findall(r"(?:最终判定|结论)[:：]?\s*(GO|CONDITIONAL GO|NO-GO)(?![-\w])", text)
    check("single_explicit_verdict", len(set(verdicts)) == 1 and len(verdicts) >= 1, verdicts)
    for query in QUERIES:
        check(f"report_query:{query}", query in text or query in (RESULTS.read_text(encoding="utf-8") if RESULTS.is_file() else ""))
    data: dict = {}
    if RESULTS.is_file():
        try:
            data = json.loads(RESULTS.read_text(encoding="utf-8"))
            check("results_json_valid", True)
        except Exception as exc:
            check("results_json_valid", False, str(exc))
    query_rows = data.get("queries", []) if isinstance(data, dict) else []
    mobile_rows = data.get("mobile", []) if isinstance(data, dict) else []
    check("all_17_queries_recorded", {r.get("query") for r in query_rows if isinstance(r, dict)} == set(QUERIES), len(query_rows))
    check("all_7_widths_recorded", {r.get("width") for r in mobile_rows if isinstance(r, dict)} == set(WIDTHS), sorted({r.get("width") for r in mobile_rows if isinstance(r, dict)}))
    for group_name, rows in [("queries", query_rows), ("mobile", mobile_rows), ("pages", data.get("pages", []) if isinstance(data, dict) else [])]:
        required = {"status", "url", "observed", "evidence_class"}
        missing = [i for i, row in enumerate(rows) if not isinstance(row, dict) or not required.issubset(row)]
        check(f"{group_name}_evidence_fields", not missing, missing[:20])
    screenshots = list((ROOT / "docs/showcase-001/evidence").glob("*.png"))
    visual = ROOT / "docs/showcase-001/evidence/visual-index.html"
    embedded_count = 0
    if visual.is_file():
        embedded = re.findall(r'data:image/png;base64,([A-Za-z0-9+/=]+)', visual.read_text(encoding="utf-8"))
        for payload in embedded:
            try:
                if base64.b64decode(payload).startswith(b"\x89PNG\r\n\x1a\n"):
                    embedded_count += 1
            except ValueError:
                pass
    check("representative_screenshots", len(screenshots) >= 5 or embedded_count >= 12,
          {"png_files": len(screenshots), "embedded_png": embedded_count})
    business_changes = data.get("business_files_modified") if isinstance(data, dict) else "unknown"
    check("non_intrusive_scope", business_changes == [], business_changes)
    passed = all(bool(c["passed"]) for c in checks)
    record = {
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        "command": [sys.executable, *sys.argv],
        "exit_code": 0 if passed else 1,
        "values": {
            "version": "v16",
            "passed": passed,
            "checks_passed": sum(bool(c["passed"]) for c in checks),
            "checks_total": len(checks),
            "query_rows": len(query_rows),
            "mobile_rows": len(mobile_rows),
            "screenshots": len(screenshots),
            "embedded_png": embedded_count,
            "failures": [c for c in checks if not c["passed"]],
        },
    }
    RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
    with RUN_LOG.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
