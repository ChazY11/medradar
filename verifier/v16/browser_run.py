#!/usr/bin/env python3
"""Run and persist the Playwright CLI Research Center browser gate."""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
COMMAND = ["playwright-cli", "--raw", "run-code", "--filename=verifier/v16/browser.js"]
LOG = ROOT / "verifier/runs/research-center-v15.log"
OUT = ROOT / "verifier/runs/research-center-browser.json"


def append(text: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(text)


def main() -> int:
    completed = subprocess.run(COMMAND, cwd=ROOT, text=True, capture_output=True)
    timestamp = datetime.now(timezone.utc).isoformat()
    if completed.returncode or not completed.stdout.strip():
        append(f"\ntimestamp={timestamp}\ncommand={' '.join(COMMAND)}\nexit_code={completed.returncode or 1}\nvalues={completed.stderr.strip() or 'empty browser output'}\n")
        print(completed.stderr or completed.stdout, file=sys.stderr)
        return completed.returncode or 1
    try:
        output = json.loads(completed.stdout)
        if isinstance(output, str):
            output = json.loads(output)
    except (ValueError, TypeError) as error:
        append(f"\ntimestamp={timestamp}\ncommand={' '.join(COMMAND)}\nexit_code=1\nvalues=invalid browser JSON: {error}\n")
        print(completed.stdout, file=sys.stderr)
        return 1
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["", f"timestamp={output['timestamp']}", f"command={output['command']}", f"exit_code={output['exit_code']}", f"values={json.dumps(output['values'], ensure_ascii=False)}"]
    lines.extend(f"{'PASS' if result['ok'] else 'FAIL'} | {result['name']} | {result['value']}" for result in output["results"])
    append("\n".join(lines) + "\n")
    print(json.dumps(output["values"], ensure_ascii=False))
    for result in output["results"]:
        if not result["ok"]:
            print(f"FAIL | {result['name']} | {result['value']}")
    return int(output["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
