"""Daily mobile presentation checks; browser measurements are journaled separately."""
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
        [sys.executable, "-m", "pytest", "tests/test_the_nav_folds_on_a_phone.py",
         "tests/test_a_nav_menu_is_not_a_reading.py", "tests/test_the_front_door_leads_with_intelligence.py",
         "tests/test_daily_names_the_company_it_cannot_read.py", "tests/test_the_daily_reading_names_its_subject.py"],
        [sys.executable, "-m", "compileall", "-q", "medradar/radar/theme.py"],
    ]
    results = []
    for command in commands:
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        results.append({"command": command, "exit_code": completed.returncode,
                        "stdout": completed.stdout, "stderr": completed.stderr})
        print("$", " ".join(command))
        print(completed.stdout, completed.stderr, sep="")
    css = (ROOT / "medradar/radar/theme.py").read_text(encoding="utf-8")
    measurements = {"mobile_media": "@media(max-width:680px)" in css,
                    "desktop_media_guard": ".reading>.daily-filter" in css,
                    "duplicate_titles_hidden": ".reading>b{display:none}" in css,
                    "full_text_acceptance": "text_matches_production" in (ROOT / "verifier/v5/browser.py").read_text(
                        encoding="utf-8")}
    static_ok = all(measurements.values())
    exit_code = 0 if static_ok and all(item["exit_code"] == 0 for item in results) else 1
    record = {"started_at": started.isoformat(), "finished_at": datetime.now(timezone.utc).isoformat(),
              "verifier": "v5", "command": "python3 verifier/v5/verify.py", "exit_code": exit_code,
              "measurements": measurements, "results": results}
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%S_%fZ")
    (RUNS / f"{stamp}_v5.log").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    with (RUNS / "v5-history.log").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"started_at": record["started_at"], "command": record["command"],
                                 "exit_code": exit_code, "measurements": measurements}, ensure_ascii=False) + "\n")
    print(json.dumps(measurements, ensure_ascii=False, indent=2))
    print(f"VERIFIER v5 exit={exit_code}; record=verifier/runs/{stamp}_v5.log")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
