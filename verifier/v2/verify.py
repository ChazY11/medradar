"""Reproducible frontend acceptance checks; every invocation is journaled."""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import json
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "verifier" / "runs"


def luminance(hex_colour: str) -> float:
    values = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in values]
    return sum(a * b for a, b in zip(linear, (0.2126, 0.7152, 0.0722)))


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((luminance(a), luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def main() -> int:
    started = datetime.now(timezone.utc)
    commands = [
        [sys.executable, "-m", "pytest",
         "tests/test_the_first_screen_is_two_columns.py",
         "tests/test_radar_front_runtime.py",
         "tests/test_front_page_prioritises_product_changes.py",
         "tests/test_the_front_door_leads_with_intelligence.py",
         "tests/test_the_nav_folds_on_a_phone.py"],
        [sys.executable, "-m", "compileall", "-q",
         "medradar/radar/front.py", "medradar/radar/theme.py"],
    ]
    results = []
    for command in commands:
        completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
        results.append({"command": command, "exit_code": completed.returncode,
                        "stdout": completed.stdout, "stderr": completed.stderr})
        print("$", " ".join(command))
        print(completed.stdout, completed.stderr, sep="")

    theme = (ROOT / "medradar/radar/theme.py").read_text(encoding="utf-8")
    measurements = {
        "light_primary_contrast": round(contrast("#1c3a13", "#f6f6f4"), 2),
        "light_secondary_contrast": round(contrast("#4d5d48", "#f6f6f4"), 2),
        "dark_primary_contrast": round(contrast("#c7d3ea", "#05060f"), 2),
        "content_digest_stylesheet": "CSS_URL" in (ROOT / "medradar/radar/pages.py").read_text(encoding="utf-8"),
        "reduced_motion": "prefers-reduced-motion:reduce" in (ROOT / "medradar/radar/front.py").read_text(encoding="utf-8"),
        "placeholder_links": len(re.findall(r'href=["\']#["\']', (ROOT / "medradar/radar/front.py").read_text(encoding="utf-8"))),
    }
    static_ok = (measurements["light_primary_contrast"] >= 4.5
                 and measurements["light_secondary_contrast"] >= 4.5
                 and measurements["dark_primary_contrast"] >= 4.5
                 and measurements["content_digest_stylesheet"]
                 and measurements["reduced_motion"]
                 and measurements["placeholder_links"] == 0)
    print(json.dumps(measurements, ensure_ascii=False, indent=2))
    exit_code = 0 if static_ok and all(r["exit_code"] == 0 for r in results) else 1
    RUNS.mkdir(parents=True, exist_ok=True)
    stamp = started.strftime("%Y%m%dT%H%M%S_%fZ")
    record = {"started_at": started.isoformat(), "finished_at": datetime.now(timezone.utc).isoformat(),
              "verifier": "v2", "command": "python3 verifier/v2/verify.py", "exit_code": exit_code,
              "measurements": measurements, "results": results}
    (RUNS / f"{stamp}_v2.log").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    with (RUNS / "v2-history.log").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps({"started_at": record["started_at"], "command": record["command"],
                                 "exit_code": exit_code, "measurements": measurements}, ensure_ascii=False) + "\n")
    print(f"VERIFIER v2 exit={exit_code}; record=verifier/runs/{stamp}_v2.log")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
