"""Round 138, part 2: fetch the three pages and run the census ratchet - the form self-check can call.

The census itself needs saved HTML; a check must be able to produce it. This wraps the login, the three fetches and the ratchet, so the
item is one command with a meaningful exit code:

    0  no new unexplained number, 1 a new one appeared, 3 cannot check (no service, no baseline, no auth)
"""

from __future__ import annotations

import argparse
import base64
import http.cookiejar
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8791"
PAGES = ("sources", "preprints", "ops")
BASELINE = "/srv/medradar/data/radar/number_census_baseline.json"
AUTH = ("alpha", "medradar-2026")


def fetch(path: str, opener: urllib.request.OpenerDirector) -> str:
    request = urllib.request.Request(f"{BASE}/{path}")
    token = base64.b64encode(f"{AUTH[0]}:{AUTH[1]}".encode()).decode()
    request.add_header("Authorization", f"Basic {token}")
    with opener.open(request, timeout=180) as response:
        return response.read().decode("utf-8", "replace")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", default=BASELINE)
    parser.add_argument("--root", default=str(ROOT))
    # Round 20 (self-audit): this check reads a larger page set than `number_census.py` does on its own, so a baseline produced by the latter
    # offered to accept 75 numbers while this one measured 316 - the ratchet could never be satisfied by the tool that owns the baseline.
    # Accepting has to be done by whoever measured, against the same pages.
    # Round 40, measured: a baseline taken during a deploy window recorded **382** numbers because some pages were mid-restart; the next run with
    # every page healthy "found" 21 new ones. Take the baseline only when the census already reads the full page set, and verify by running it twice.
    parser.add_argument("--update-baseline", action="store_true",
                        help="record every number this run saw as accepted")
    args = parser.parse_args(argv)

    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    with tempfile.TemporaryDirectory() as folder:
        arguments = []
        for page in PAGES:
            try:
                html = fetch(page, opener)
            except Exception as error:  # noqa: BLE001
                print(f"  说不了：取不到 /{page}（{type(error).__name__}）")
                return 3
            target = Path(folder) / f"{page}.html"
            target.write_text(html, encoding="utf-8")
            arguments.append(f"{page}={target}")
        command = [sys.executable, str(Path(args.root) / "tools" / "number_census.py"),
                   "--html", *arguments, "--baseline", args.baseline]
        if args.update_baseline:
            command.append("--update-baseline")
        completed = subprocess.run(command, capture_output=True, text=True)
        print(completed.stdout.rstrip())
        if completed.stderr.strip():
            print(completed.stderr.rstrip(), file=sys.stderr)
        return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
