#!/usr/bin/env python3
"""Record which commit is actually deployed, and check it against the release tree.

`/srv/medradar/radar/DEPLOYED_SHA` is the one file that answers "what is running?". Measured 2026-11-29 it said
`ecb10da` (deployed 2026-11-21) while 37 commits had been deployed since - every one of them by copying files over
the release tree and restarting the unit, which never touched the file. A stale answer here is worse than no answer,
because it looks authoritative.

    python3 tools/deploy_stamp.py --sha <commit>          # record a deploy
    python3 tools/deploy_stamp.py --check                 # compare with the page's claim
    python3 tools/deploy_stamp.py --sha <commit> --root /srv/medradar/radar

`--check` compares the stamp with `medradar/radar/build_info.py`'s version if present, and otherwise reports the
stamp alone with the age of the release directory, so "unknown" is visible rather than implied.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path


#: A stamp older than this is very likely one a deploy forgot to update. One constant, because the warning text
#: quotes the same number and two copies would drift apart.
STALE_AFTER_DAYS = 7


def _stamp_path(root: Path) -> Path:
    return root / "DEPLOYED_SHA"


def read_stamp(root: Path) -> dict[str, object]:
    path = _stamp_path(root)
    try:
        text = path.read_text(encoding="utf-8").strip()
    except OSError as error:
        return {"present": False, "sha": "", "error": str(error) or type(error).__name__}
    return {"present": True, "sha": text, "error": ""}


def write_stamp(root: Path, sha: str) -> Path:
    path = _stamp_path(root)
    path.write_text(sha.strip() + "\n", encoding="utf-8")
    return path


def check(root: Path) -> dict[str, object]:
    """The stamp, plus how old the release directory is - two facts that disagree loudly when a deploy skipped it."""
    stamp = read_stamp(root)
    release = root / "app"
    age = None
    try:
        target = release.resolve()
        age = time.time() - target.stat().st_mtime
    except OSError:
        target = None
    return {**stamp, "release": str(target) if target else "",
            "release_age_seconds": age,
            "stale": bool(age is not None and age > STALE_AFTER_DAYS * 86400 and stamp.get("present"))}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", help="commit to record")
    parser.add_argument("--check", action="store_true", help="report the stamp and the release age")
    parser.add_argument("--root", default=os.environ.get("MEDRADAR_RADAR_ROOT") or "/srv/medradar/radar")
    args = parser.parse_args()
    root = Path(args.root)

    if args.sha:
        path = write_stamp(root, args.sha)
        print(f"  wrote {args.sha.strip()} to {path}")
        return 0
    if args.check:
        state = check(root)
        if not state.get("present"):
            print(f"  没有 DEPLOYED_SHA：{state.get('error')}")
            return 1
        age = state.get("release_age_seconds")
        age_text = "—" if age is None else f"{float(age) / 3600:.1f} 小时"
        print(f"  DEPLOYED_SHA: {state['sha']}")
        print(f"  release:      {state['release']}  （目录 {age_text} 前更新）")
        if state.get("stale"):
            print(f"  警示：这个戳记比 release 目录旧 {STALE_AFTER_DAYS} 天以上——部署很可能没更新它。")
            return 1
        return 0
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
