#!/usr/bin/env python3
"""PRODUCT DEFECT OFFENSIVE-001 / v4 acceptance for #574 lineage semantics.

Measures the inherited #773 extraction plus this branch's relation-type persistence, stale-edge
removal, direct K263007 sample and shifted-font OCR eligibility. It deliberately does not claim
production UI acceptance or K263827 recovery; those require deployment and a successful source
fetch respectively. Every run is appended under verifier/runs.
"""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TESTS = [
    "tests/test_lineage_relation_scope.py",
    "tests/test_a_cued_predicate_is_found_and_noise_is_not.py",
    "tests/test_an_indexed_association_is_not_a_claim.py",
    "tests/test_audit_12_the_lineage_called_mentions_claims.py",
    "tests/test_research_loop_turns_an_event_into_a_record.py",
]


def main() -> int:
    command = [sys.executable, "-m", "pytest", *TESTS, "--no-header"]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    summary = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else "no output"
    values = {
        "version": "v4",
        "offline": {
            "command": command, "exit_code": result.returncode,
            "summary": summary, "passed": result.returncode == 0,
            "output_tail": "\n".join(result.stdout.splitlines()[-25:]) if result.returncode else "",
        },
        "production_ui_claimed": False,
        "k263827_recovery_claimed": False,
        "passed": result.returncode == 0,
    }
    record = {
        "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
        "command": [sys.executable, *sys.argv],
        "exit_code": 0 if values["passed"] else 1,
        "values": values,
    }
    runs = ROOT / "verifier" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with (runs / "product-defect-offensive-v4.txt").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
