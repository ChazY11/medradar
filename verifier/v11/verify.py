#!/usr/bin/env python3
"""Acceptance gate for TOTAL ASSET INTEGRATION-001, slice v11."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TARGETED = [
    "tests/test_front_page_prioritises_product_changes.py",
    "tests/test_research_reading_experience.py",
    "tests/test_radar_front_runtime.py",
    "tests/test_the_first_screen_is_two_columns.py",
    "tests/test_the_front_page_falls_back_to_server_rows.py",
    "tests/test_research_pages_regulatory.py",
    "tests/test_research_pages_regulatory_submission.py",
    "tests/test_research_can_be_filtered.py",
    "tests/test_the_research_list_says_how_many_and_pages.py",
    "tests/test_the_research_record_links_to_the_device_page.py",
    "tests/test_the_research_text_glosses_table_names.py",
    "tests/test_the_research_record_shows_spec_values_not_only_a_count.py",
    "tests/test_a_research_record_has_a_page.py",
]


def run(command: list[str], timeout: int = 300) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                timeout=timeout)
        output = result.stdout
        code = result.returncode
    except subprocess.TimeoutExpired as error:
        output = (error.stdout or "") if isinstance(error.stdout, str) else ""
        output += f"\nTIMEOUT after {timeout}s"
        code = 124
    lines = output.strip().splitlines()
    return {"command": command, "exit_code": code,
            "summary": lines[-1] if lines else "",
            "output_tail": "\n".join(lines[-30:]) if code else ""}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    checks = [run([sys.executable, "-m", "pytest", *TARGETED, "--no-header"])]
    if args.full:
        checks.append(run([sys.executable, "-m", "medradar", "selftest"], timeout=300))
        checks.append(run([sys.executable, "tools/governance/check_licence.py", "--summary"]))
    passed = all(check["exit_code"] == 0 for check in checks)
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv],
              "exit_code": 0 if passed else 1,
              "values": {"version": "v11", "full": args.full, "checks": checks,
                         "passed": passed}}
    destination = ROOT / "verifier" / "runs" / "total-asset-integration-v11.log"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
