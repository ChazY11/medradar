"""Which build is running, and whether the deployment looks consistent with its own sources.

Round 192. `/srv/medradar/radar/DEPLOYED_SHA` answered "which commit" for anyone with ssh, and nobody else. A reader
comparing a screenshot with a colleague needs the version in the page, and a maintainer needs the drift result without
logging in.

Two files, both written by things that already run:

    DEPLOYED_SHA                     written by deploy_radar.sh, or by tools/deploy_stamp.py
    data/radar/deploy_state.json     written by the nightly after the drift and stamp steps

Anything absent is reported as unknown rather than guessed - a footer that invents a version is worse than one that
says it does not know.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

#: How old a release may be before the footer says so. A week without a deploy is not an error; it is a fact a
#: reader may want, and the wording is neutral.
OLD_RELEASE_SECONDS = 14 * 24 * 3600


def _radar_root() -> Path:
    return Path(os.environ.get("MEDRADAR_RADAR_ROOT") or "/srv/medradar/radar")


def _newest_source_mtime(release: Path) -> float | None:
    """Newest mtime among the release's own .py files (skipping __pycache__); None when there is none."""
    newest: float | None = None
    for path in release.rglob("*.py"):
        if "__pycache__" in path.parts:
            continue
        try:
            stamp = path.stat().st_mtime
        except OSError:
            continue
        if newest is None or stamp > newest:
            newest = stamp
    return newest


def read(*, root: Path | None = None, now: float | None = None) -> dict[str, Any]:
    """The stamp, the release age, and the last recorded consistency check."""
    base = root or _radar_root()
    stamp = time.time() if now is None else float(now)
    out: dict[str, Any] = {"sha": "", "short": "", "release": "", "age_seconds": None,
                           "drift": None, "selfcheck": None, "checked_at": "", "unknown": ""}
    try:
        out["sha"] = (base / "DEPLOYED_SHA").read_text(encoding="utf-8").strip()
        out["short"] = out["sha"][:7]
    except OSError as error:
        out["unknown"] = f"没有部署戳记（{type(error).__name__}）"
    try:
        target = (base / "app").resolve()
        out["release"] = target.name
        # PHASE III (2026-12-29, real Chrome experience): the release directory's mtime only moves when an entry is
        # created, so file-level hot deploys (cp + restart) left the footer saying "部署 7 天前" for code written
        # minutes ago. deploy_stamp.py --check already measures the newest source mtime; the footer now uses the
        # same subject. No readable .py falls back to the directory mtime.
        newest = _newest_source_mtime(target)
        out["age_seconds"] = stamp - (newest if newest is not None else target.stat().st_mtime)
    except OSError:
        pass
    state_file = Path(os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar") / "deploy_state.json"
    try:
        state = json.loads(state_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return out
    if isinstance(state, dict):
        if state.get("drift") is not None:
            out["drift"] = int(state["drift"])
        out["checked_at"] = str(state.get("checked_at") or "")
        report = state.get("selfcheck")
        if isinstance(report, dict):
            out["selfcheck"] = {
                "total": int(report.get("total") or 0),
                "failed": int(report.get("failed") or 0),
                "skipped": int(report.get("skipped") or 0),
                "failed_names": [str(name) for name in report.get("failed_names") or []],
            }
    return out


def footer_text(state: dict[str, Any]) -> str:
    """One short line for every page. Empty when nothing is known, so no page claims a version it cannot see."""
    if not state.get("short"):
        return ""
    parts = [f"版本 {state['short']}"]
    age = state.get("age_seconds")
    if age is not None:
        days = float(age) / 86400
        parts.append(f"部署 {days:.0f} 天前" if days >= 1 else "今天部署")
    if state.get("drift"):
        parts.append(f"与仓库有 {state['drift']} 处差异")
    return " · ".join(parts)
