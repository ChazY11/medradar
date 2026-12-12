"""Static and legacy checks for the device reading-order slice."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import hashlib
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
        [sys.executable, "-m", "compileall", "-q", "medradar/radar/theme.py", "verifier/v6/browser.py"],
    ]
    results = []
    for command in commands:
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        results.append({"command": command, "exit_code": completed.returncode,
                        "stdout": completed.stdout, "stderr": completed.stderr})
        print("$", " ".join(command))
        print(completed.stdout, completed.stderr, sep="")
    css = (ROOT / "medradar/radar/theme.py").read_text(encoding="utf-8")
    measurements = {"unique_review_selector": 'main > .card:has(a[href="#s1"])' in css,
                    "review_after_work": "order:10" in css,
                    "device_logic_untouched": hashlib.sha256((ROOT / "medradar/radar/device_view.py").read_bytes()
                        ).hexdigest() == "7329ef6b6cecd21dfcf2137723933c34d87920448dd01d57944268a2dc2997eb",
                    "browser_text_gate": "text_matches_production" in (ROOT / "verifier/v6/browser.py").read_text(
                        encoding="utf-8")}
    static_ok = all(measurements.values())
    exit_code = 0 if static_ok and all(item["exit_code"] == 0 for item in results) else 1
    record = {"started_at": started.isoformat(), "finished_at": datetime.now(timezone.utc).isoformat(),
              "verifier": "v6", "command": "python3 verifier/v6/verify.py", "exit_code": exit_code,
              "measurements": measurements, "results": results}
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%S_%fZ")
    (RUNS / f"{stamp}_v6.log").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    with (RUNS / "v6-history.log").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"started_at": record["started_at"], "command": record["command"],
                                 "exit_code": exit_code, "measurements": measurements}, ensure_ascii=False) + "\n")
    print(json.dumps(measurements, ensure_ascii=False, indent=2))
    print(f"VERIFIER v6 exit={exit_code}; record=verifier/runs/{stamp}_v6.log")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
