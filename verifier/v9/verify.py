#!/usr/bin/env python3
"""PRODUCT DEFECT OFFENSIVE-001 / v9 acceptance for #574 visible lineage scopes."""
from __future__ import annotations

import datetime as dt
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
TESTS = [
    "tests/test_lineage_display.py",
    "tests/test_lineage_relation_scope.py",
    "tests/test_a_cued_predicate_is_found_and_noise_is_not.py",
    "tests/test_an_indexed_association_is_not_a_claim.py",
]


def main() -> int:
    command = [sys.executable, "-m", "pytest", *TESTS, "--no-header"]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(command, cwd=ROOT, env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    values = {
        "version": "v9",
        "offline": {"command": command, "exit_code": result.returncode,
                    "summary": result.stdout.strip().splitlines()[-1],
                    "passed": result.returncode == 0,
                    "output_tail": "\n".join(result.stdout.splitlines()[-20:]) if result.returncode else ""},
        "k263827_recovery_claimed": False,
        "passed": result.returncode == 0,
    }
    record = {"timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
              "command": [sys.executable, *sys.argv], "exit_code": 0 if values["passed"] else 1,
              "values": values}
    runs = ROOT / "verifier" / "runs"
    runs.mkdir(parents=True, exist_ok=True)
    with (runs / "product-defect-offensive-v9.txt").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
