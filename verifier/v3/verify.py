"""Research-reader acceptance; journal every invocation without weakening prior versions."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "verifier" / "runs"


def main() -> int:
    started = datetime.now(timezone.utc)
    commands = [
        [sys.executable, "-m", "pytest", "tests/test_a_research_record_has_a_page.py",
         "tests/test_research_reading_experience.py"],
        [sys.executable, "-m", "compileall", "-q", "medradar/radar/research_experience.py",
         "medradar/radar/research_pages.py"],
    ]
    results = []
    for command in commands:
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        results.append({"command": command, "exit_code": completed.returncode,
                        "stdout": completed.stdout, "stderr": completed.stderr})
        print("$", " ".join(command))
        print(completed.stdout, completed.stderr, sep="")
    source = (ROOT / "medradar/radar/research_experience.py").read_text(encoding="utf-8")
    measurements = {
        "external_scripts": source.count("<script src"),
        "placeholder_links": source.count('href="#"'),
        "native_disclosures": source.count("<details"),
        "unsafe_protocol_test_present": (ROOT / "tests/test_research_reading_experience.py").read_text(
            encoding="utf-8").count("javascript:"),
    }
    static_ok = (measurements["external_scripts"] == 0 and measurements["placeholder_links"] == 0
                 and measurements["native_disclosures"] >= 2 and measurements["unsafe_protocol_test_present"] >= 1)
    exit_code = 0 if static_ok and all(item["exit_code"] == 0 for item in results) else 1
    record = {"started_at": started.isoformat(), "finished_at": datetime.now(timezone.utc).isoformat(),
              "verifier": "v3", "command": "python3 verifier/v3/verify.py", "exit_code": exit_code,
              "measurements": measurements, "results": results}
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%S_%fZ")
    (RUNS / f"{stamp}_v3.log").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    with (RUNS / "v3-history.log").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"started_at": record["started_at"], "command": record["command"],
                                 "exit_code": exit_code, "measurements": measurements}, ensure_ascii=False) + "\n")
    print(json.dumps(measurements, ensure_ascii=False, indent=2))
    print(f"VERIFIER v3 exit={exit_code}; record=verifier/runs/{stamp}_v3.log")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
