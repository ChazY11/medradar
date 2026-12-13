#!/usr/bin/env python3
"""PRODUCT DEFECT OFFENSIVE-001 / v10 acceptance for #572 PMA and product-name identity."""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
TESTS = [
    "tests/test_pma_route_guard.py",
    "tests/test_product_name_identity.py",
    "tests/test_device_official_documents.py",
    "tests/test_a_clearance_we_hold_the_letter_for_is_findable.py",
    "tests/test_radar_intel_sources.py::test_a_device_miss_distinguishes_an_absent_identifier_from_a_non_identifier",
    "tests/product/test_device_model.py",
    "tests/product/test_identity.py",
    "tests/product/test_api.py",
]
EXPECTED = {"P230035": "AGENT", "P200029": "TheraSphere", "P160054": "HeartMate 3",
            "P250022": "Volt PFA", "P790017": "PMA"}


def _offline() -> dict:
    command = [sys.executable, "-m", "pytest", *TESTS, "--no-header"]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    return {"command": command, "exit_code": result.returncode,
            "summary": result.stdout.strip().splitlines()[-1], "passed": result.returncode == 0,
            "output_tail": "\n".join(result.stdout.splitlines()[-25:]) if result.returncode else ""}


def _fetch(query: str) -> str:
    url = "https://medradar.icu/device?query=" + urllib.parse.quote(query, safe="")
    with urllib.request.urlopen(url, timeout=45) as response:
        return response.read().decode("utf-8", "replace")


def _text(body: str) -> str:
    body = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", body, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))


def _production() -> dict:
    checks: dict[str, bool] = {}
    details: dict[str, str] = {}
    for query, expected in EXPECTED.items():
        try:
            body = _fetch(query)
            text = _text(body)
            checks[query] = expected.lower() in text.lower() and "DemeGUT" not in text and "Demetech" not in text
            if query != "P790017":
                checks[query] = checks[query] and "cfPMA/pma.cfm?id=" + query in body
            details[query] = text[:180]
        except Exception as error:
            checks[query] = False
            details[query] = f"{type(error).__name__}: {error}"
    for query in ("P230035/S001", "P230035/S999", "P999999"):
        try:
            text = _text(_fetch(query))
            if query == "P230035/S001":
                checks[query] = ("AGENT" in text and "S001" in text and "没有找到" not in text
                                 and "DemeGUT" not in text)
            elif query == "P230035/S999":
                checks[query] = "本地 PMA 审批记录没有这个号码" in text and "AGENT" not in text
            else:
                checks[query] = ("本地 PMA 审批记录没有这个号码" in text
                                 and "未使用型号、品牌或公司名包含回退" in text
                                 and "DemeGUT" not in text and "Wrong Unknown" not in text)
            details[query] = text[:180]
        except Exception as error:
            checks[query] = False
            details[query] = f"{type(error).__name__}: {error}"
    return {"checks": checks, "details": details, "passed": all(checks.values())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--production", action="store_true")
    args = parser.parse_args()
    values: dict[str, object] = {"version": "v10", "offline": _offline()}
    if args.production:
        values["production"] = _production()
    values["passed"] = values["offline"]["passed"] and values.get("production", {}).get("passed", True)
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "exit_code": 0 if values["passed"] else 1,
              "values": values}
    runs = ROOT / "verifier" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with (runs / "product-defect-offensive-v10.txt").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
