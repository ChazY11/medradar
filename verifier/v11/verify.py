#!/usr/bin/env python3
"""PRODUCT IDENTITY BREAKTHROUGH-001 acceptance: natural search, device identity, PMA supplements."""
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
    "tests/test_product_identity_breakthrough.py",
    "tests/test_pma_route_guard.py",
    "tests/test_product_name_identity.py",
    "tests/test_a_chinese_category_reaches_a_product_code.py",
    "tests/test_a_category_word_answers_with_a_product_code_not_one_device.py",
]


def offline() -> dict:
    command = [sys.executable, "-m", "pytest", *TESTS, "--no-header"]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    lines = result.stdout.strip().splitlines()
    return {"command": command, "exit_code": result.returncode,
            "summary": lines[-1] if lines else "", "passed": result.returncode == 0,
            "output_tail": "\n".join(lines[-30:]) if result.returncode else ""}


def fetch(query: str) -> tuple[str, str]:
    url = "https://medradar.icu/device?" + urllib.parse.urlencode({"query": query, "from": "search"})
    with urllib.request.urlopen(url, timeout=45) as response:
        return response.read().decode("utf-8", "replace"), response.geturl()


def text(body: str) -> str:
    body = re.sub(r"<script\b.*?</script>|<style\b.*?</style>", "", body, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))


def production() -> dict:
    checks: dict[str, bool] = {}
    details: dict[str, str] = {}
    for query in ("强生 45mm 电动吻合器", "ETHICON 4000", "美敦力 Sonicision 7 无线超声刀",
                  "Signia 吻合平台", "LigaSure 7mm 血管闭合器", "迈瑞患者监护仪",
                  "Evita V800 呼吸机", "不存在的型号"):
        try:
            body, final_url = fetch(query)
            plain = text(body)
            if query == "强生 45mm 电动吻合器":
                ok = all(value in body for value in ("K252739", "EC3DT45C", "EC3DT45S", "EC3DT45L"))
                ok = ok and "K250835" not in body and "ER45W" not in body and "查询理解" in plain
            elif query == "ETHICON 4000":
                ok = "K252739" in body and "K250835" in body and "没有找到" not in plain
            elif query == "美敦力 Sonicision 7 无线超声刀":
                ok = "K212301" in body and "Covidien" in body and "K200427" not in body
            elif query == "Signia 吻合平台":
                ok = "K160176" in body and "K170348" not in body
            elif query == "LigaSure 7mm 血管闭合器":
                ok = "LigaSure" in body and "7 mm" in plain and "K031011" not in body
            elif query == "迈瑞患者监护仪":
                ok = "Mindray" in body and "K213799" in body and "DC-32" not in body
            elif query == "Evita V800 呼吸机":
                ok = "K253647" in body and "Evita (V800)" in body and "Evita (V600)" not in body
            else:
                ok = "没有找到" in plain and "查询理解" not in plain
            checks[query] = ok
            details[query] = json.dumps({"final_url": final_url, "text": plain[:220]}, ensure_ascii=False)
        except Exception as error:
            checks[query] = False
            details[query] = f"{type(error).__name__}: {error}"
    for number, day in (("P230035S008", "2026-11-13"), ("P160054S008", "2018-10-18")):
        try:
            body, _ = fetch(number)
            plain = text(body)
            checks[number] = ("cfPMA/pma.cfm?id=" + number in body and "FDA 补充批准" in plain
                              and day in plain and "进入 UDI 注册表" not in plain)
            details[number] = plain[:220]
        except Exception as error:
            checks[number] = False
            details[number] = f"{type(error).__name__}: {error}"
    try:
        body, _ = fetch("K160176")
        checks["K160176"] = "Signia Stapler" in body and "批文身份" not in body
        details["K160176"] = text(body)[:220]
    except Exception as error:
        checks["K160176"] = False
        details["K160176"] = f"{type(error).__name__}: {error}"
    for query, expected in (("K212301", "Covidien"), ("P200029", "TheraSphere")):
        try:
            body, _ = fetch(query)
            checks[query] = expected in body and "没有找到" not in text(body)
            if query == "P200029":
                checks[query] = checks[query] and "cfPMA/pma.cfm?id=P200029" in body
            details[query] = text(body)[:220]
        except Exception as error:
            checks[query] = False
            details[query] = f"{type(error).__name__}: {error}"
    return {"checks": checks, "details": details, "passed": all(checks.values())}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--production", action="store_true")
    parser.add_argument("--production-only", action="store_true")
    args = parser.parse_args()
    values: dict[str, object] = {"version": "v11"}
    if not args.production_only:
        values["offline"] = offline()
    if args.production or args.production_only:
        values["production"] = production()
    values["passed"] = all(part.get("passed", False) for key, part in values.items()
                           if key != "version" and isinstance(part, dict))
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "exit_code": 0 if values["passed"] else 1,
              "values": values}
    runs = ROOT / "verifier" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with (runs / "product-identity-breakthrough-v11.txt").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
