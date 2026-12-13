#!/usr/bin/env python3
"""PRODUCT DEFECT OFFENSIVE-001 / v8 acceptance for #577 company navigation."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
TESTS = ["tests/test_company_route_identity.py", "tests/product/test_api.py",
         "tests/product/test_identity.py", "tests/product/test_device_model.py"]
PRODUCTION = {
    "Shenzhen Mindray Bio -medical Electronics Co., L td .": "Shenzhen Mindray Bio-Medical Electronics Co., Ltd.",
    "s Name and Address: Abbott Molecular , Inc.": "Abbott Molecular, Inc.",
}


def _offline() -> dict:
    command = [sys.executable, "-m", "pytest", *TESTS, "--no-header"]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    return {"command": command, "exit_code": result.returncode,
            "summary": result.stdout.strip().splitlines()[-1], "passed": result.returncode == 0,
            "output_tail": "\n".join(result.stdout.splitlines()[-20:]) if result.returncode else ""}


def _production() -> dict:
    checks = {}
    details = {}
    for query, expected in PRODUCTION.items():
        url = "https://medradar.icu/company?" + urllib.parse.urlencode({"q": query})
        try:
            with urllib.request.urlopen(url, timeout=45) as response:
                body = response.read().decode("utf-8", "replace")
                final_url = response.url
            checks[query] = expected in body and "没有找到" not in body
            details[query] = final_url
        except Exception as error:
            checks[query] = False
            details[query] = f"{type(error).__name__}: {error}"
    return {"checks": checks, "details": details, "passed": all(checks.values())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--production", action="store_true")
    args = parser.parse_args()
    values: dict[str, object] = {"version": "v8", "offline": _offline()}
    if args.production:
        values["production"] = _production()
    values["passed"] = values["offline"]["passed"] and values.get("production", {}).get("passed", True)
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "exit_code": 0 if values["passed"] else 1,
              "values": values}
    runs = ROOT / "verifier" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with (runs / "product-defect-offensive-v8.txt").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
