#!/usr/bin/env python3
"""Is the running service actually running the code that is on disk?

Round 438. **This question cost three rounds in one session.** Each time the sequence was: edit, test green, deploy,
`systemctl restart`, fetch the page - and the page was the *previous* build. The checks that were run all answered a
different question:

* ``/proc/<pid>/root/.../pages.py`` - the file **on disk**, which was correct.
* a fresh interpreter importing the module - also correct, and also not the process.
* ``systemctl is-active`` - the process was up; nothing said *which bytes* it had.

The one check that would have caught it every time is a comparison of two timestamps: **the process started before
the newest file was written, so it cannot be running it.**

    usage: python tools/deploy_freshness.py --root /srv/medradar/radar/app --unit medradar-radar-web

Exit 0 when the process started after the newest source file, 1 when it did not, 2 when the question cannot be
answered (no unit, no pid, unreadable /proc) - which is not a pass, because an unanswerable check that reports
success is how this defect survived three deploys.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

#: Source suffixes worth comparing. Data files change constantly and are not loaded at import.
SUFFIXES = (".py",)


def _unit_pid(unit: str) -> int | None:
    try:
        raw = subprocess.run(["systemctl", "show", unit, "-p", "MainPID", "--value"],
                             capture_output=True, text=True, timeout=10).stdout.strip()
        pid = int(raw or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    return pid or None


def _process_start(pid: int) -> float | None:
    """Wall-clock start of `pid`, from /proc - no ps parsing, no locale.

    ``stat`` field 22 is starttime in clock ticks since boot; ``/proc/uptime`` gives the boot instant. Both are
    needed, and neither is a formatted date string, so nothing here depends on the system locale.
    """
    try:
        fields = Path(f"/proc/{pid}/stat").read_text(encoding="ascii", errors="replace").rsplit(")", 1)[1].split()
        start_ticks = int(fields[19])
        uptime = float(Path("/proc/uptime").read_text(encoding="ascii").split()[0])
        ticks = float(subprocess.run(["getconf", "CLK_TCK"], capture_output=True, text=True).stdout.strip() or 100)
    except (OSError, IndexError, ValueError, subprocess.SubprocessError):
        return None
    import time

    boot = time.time() - uptime
    return boot + start_ticks / ticks


def _newest_source(root: Path) -> tuple[float, str] | None:
    newest: tuple[float, str] | None = None
    for path in root.rglob("*"):
        if path.suffix not in SUFFIXES or not path.is_file():
            continue
        # The tests are not imported by the service, and they are written last on every commit.
        if "tests" in path.parts or "__pycache__" in path.parts:
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if newest is None or mtime > newest[0]:
            newest = (mtime, str(path.relative_to(root)))
    return newest


def check(root: Path, unit: str) -> tuple[int, str]:
    pid = _unit_pid(unit)
    if pid is None:
        return 2, f"{unit}: no MainPID - is the unit running?"
    started = _process_start(pid)
    if started is None:
        return 2, f"pid {pid}: cannot read /proc/{pid}/stat"
    newest = _newest_source(root)
    if newest is None:
        return 2, f"{root}: no source files found - wrong root?"
    mtime, name = newest
    if started >= mtime:
        return 0, (f"pid {pid} started {started - mtime:.0f}s after the newest source "
                   f"({name}) - the process is running this build")
    return 1, (f"pid {pid} started {mtime - started:.0f}s BEFORE the newest source ({name}) was written - "
               f"the process is running an older build; restart {unit} after the files are in place")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", default="/srv/medradar/radar/app",
                        help="the directory the service imports from")
    parser.add_argument("--unit", default="medradar-radar-web")
    args = parser.parse_args()
    code, message = check(Path(args.root), args.unit)
    print(f"      {message}")
    return code


if __name__ == "__main__":
    sys.exit(main())
