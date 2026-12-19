#!/usr/bin/env python3
"""Persist the v17 production-router Playwright gate."""
from __future__ import annotations
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone
ROOT = Path(__file__).resolve().parents[2]
COMMAND = ["playwright-cli", "--raw", "run-code", "--filename=verifier/v17/browser.js"]
LOG = ROOT / "verifier/runs/research-center-v17.log"
OUT = ROOT / "verifier/runs/research-center-integration.json"
def append(text: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as handle: handle.write(text)
def main() -> int:
    run = subprocess.run(COMMAND, cwd=ROOT, text=True, capture_output=True)
    if run.returncode or not run.stdout.strip():
        append(f"\ntimestamp={datetime.now(timezone.utc).isoformat()}\ncommand={' '.join(COMMAND)}\nexit_code={run.returncode or 1}\nvalues={run.stderr.strip() or 'empty browser output'}\n")
        print(run.stderr or run.stdout, file=sys.stderr)
        return run.returncode or 1
    try:
        output = json.loads(run.stdout)
        if isinstance(output, str): output = json.loads(output)
    except (ValueError, TypeError) as error:
        append(f"\ntimestamp={datetime.now(timezone.utc).isoformat()}\ncommand={' '.join(COMMAND)}\nexit_code=1\nvalues=invalid JSON: {error}\n")
        return 1
    OUT.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = ["", f"timestamp={output['timestamp']}", f"command={output['command']}", f"exit_code={output['exit_code']}", f"values={json.dumps(output['values'], ensure_ascii=False)}"]
    lines.extend(f"{'PASS' if item['ok'] else 'FAIL'} | {item['name']} | {item['value']}" for item in output["results"])
    append("\n".join(lines) + "\n")
    print(json.dumps(output["values"], ensure_ascii=False))
    for item in output["results"]:
        if not item["ok"]: print(f"FAIL | {item['name']} | {item['value']}")
    return int(output["exit_code"])
if __name__ == "__main__": raise SystemExit(main())
