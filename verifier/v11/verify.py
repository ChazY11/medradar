"""Verifier v11 for TECHNICAL DOSSIER BREAKTHROUGH-001.

Measures the actual report generator and HTML renderer, not a static demo. It appends every invocation,
including failures, to verifier/runs/technical-dossier-v11.txt.
"""
from __future__ import annotations

import datetime as dt
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "verifier" / "runs"
LOG = RUNS / "technical-dossier-v11.txt"
TESTS = [
    "tests/test_technical_dossier_evidence.py",
    "tests/test_research_pages_regulatory.py",
    "tests/test_research_pages_regulatory_submission.py",
    "tests/test_research_pages_event_id.py",
    "tests/test_research_loop_turns_an_event_into_a_record.py",
    "tests/test_the_research_record_shows_spec_values_not_only_a_count.py",
    "tests/test_a_specs_gap_names_the_right_reason.py",
    "tests/test_a_letter_states_facts_but_no_specs.py",
    "tests/test_refresh_reports_rerenders_stored_reports.py",
]


def main() -> int:
    RUNS.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, "-m", "pytest", *TESTS, "--no-header"]
    env = os.environ.copy()
    started = dt.datetime.now(dt.timezone.utc).isoformat()
    result = subprocess.run(command, cwd=ROOT, env=env, text=True, capture_output=True)
    output = (result.stdout + result.stderr).strip()
    tail = output.splitlines()[-1] if output else "no output"
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(f"\n[{started}] cwd={ROOT}\ncommand={' '.join(command)}\n")
        handle.write(f"exit_code={result.returncode}\nsummary={tail}\n")
        if result.returncode:
            handle.write(output[-12000:] + "\n")
    print(output)
    print(f"verifier_log={LOG.relative_to(ROOT)} exit_code={result.returncode}")
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
