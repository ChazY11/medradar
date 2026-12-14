#!/usr/bin/env python3
"""Acceptance gate for TOTAL ASSET INTEGRATION-001, archived-document slice v13."""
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
    "tests/test_research_document_sections.py",
    "tests/test_research_evidence_links.py",
    "tests/test_research_loop_turns_an_event_into_a_record.py",
    "tests/test_research_reading_experience.py",
    "tests/test_research_source_url.py",
    "tests/test_research_pages_regulatory.py",
    "tests/test_research_pages_regulatory_submission.py",
]


def run(command: list[str], timeout: int = 300) -> dict:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        output, code = result.stdout, result.returncode
    except subprocess.TimeoutExpired as error:
        output = error.stdout if isinstance(error.stdout, str) else ""
        code = 124
    lines = output.strip().splitlines()
    return {"command": command, "exit_code": code,
            "summary": lines[-1] if lines else "",
            "output_tail": "\n".join(lines[-20:])[-4000:] if code else ""}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    args = parser.parse_args()
    checks = [run([sys.executable, "-m", "pytest", *TARGETED, "--no-header"])]
    if args.full:
        checks.append(run([sys.executable, "-m", "medradar", "selftest"]))
        checks.append(run([sys.executable, "tools/governance/check_licence.py", "--summary"]))
    passed = all(check["exit_code"] == 0 for check in checks)
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "exit_code": 0 if passed else 1,
              "values": {"version": "v13", "full": args.full, "passed": passed, "checks": checks}}
    destination = ROOT / "verifier" / "runs" / "total-asset-integration-v13.log"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
