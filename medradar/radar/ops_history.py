"""The nightly's own record, appended once per night, so "is this getting worse" needs no log reading.

Round 26. `/ops` answered "how are things now" and nothing answered "how have they been". Each night appends one line:
self-check totals, the age of each dataset, the nightly step tally, and the deployed commit. Seven of them are summarised
on the page.

What this refuses to do: fill a missing night. A night that did not run leaves a **hole**, and the summary counts the
holes separately - an average over the days that happened, presented as "the last week", is the same lie as a truncated
export labelled as the set.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

HISTORY_NAME = "ops_history.jsonl"
KEEP_ENTRIES = 400


def history_path(radar_dir: Path | str | None = None) -> Path:
    base = Path(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    return base / HISTORY_NAME


def record(radar_dir: Path | str | None, entry: dict[str, Any]) -> Path:
    """Append one night. Bounded: the file keeps the last KEEP_ENTRIES lines."""
    path = history_path(radar_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **entry}
    lines: list[str] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    lines.append(json.dumps(row, ensure_ascii=False))
    # Round 42: trimming used to be silent, so a history that had lost its early nights looked like a history that never
    # had them. The marker keeps the fact, and `load()` reports it.
    # One marker line plus the last KEEP-1 nights. The marker is its own line: writing it over the oldest surviving night
    # would silently lose that night as well, and then the count would describe fewer losses than actually happened
    # (measured: three trims reported as two).
    nights = [line for line in lines if '"_trimmed"' not in line]
    previous = 0
    for line in lines:
        if '"_trimmed"' not in line:
            continue
        try:
            previous = int(json.loads(line).get("_trimmed") or 0)
        except ValueError:
            previous = 0
        break
    keep = max(int(KEEP_ENTRIES) - 1, 1)
    if len(nights) > keep:
        dropped = previous + (len(nights) - keep)
        marker = json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                             "_trimmed": dropped}, ensure_ascii=False)
        lines = [marker] + nights[-keep:]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def load(radar_dir: Path | str | None = None, *, days: int = 7) -> list[dict[str, Any]]:
    """The last `days` entries, newest last. A torn line is skipped rather than failing a page."""
    path = history_path(radar_dir)
    try:
        raw = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    rows: list[dict[str, Any]] = []
    for line in raw:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    return rows[-int(days):]


def summarise(entries: list[dict[str, Any]], *, today: str | None = None) -> dict[str, Any]:
    """Aggregate the entries, and count the nights that are missing.

    The holes matter more than the average: a week with three nights missing and four clean ones is not a clean week.
    """
    if not entries:
        return {"available": False}
    totals = {"selfcheck_failed": 0, "selfcheck_total": 0, "steps_ok": 0, "steps_total": 0}
    ages: dict[str, list[float]] = {}
    capability_first: dict[str, int] = {}
    capability_last: dict[str, int] = {}
    commits: list[str] = []
    for row in entries:
        for key in totals:
            totals[key] += int(row.get(key) or 0)
        for name, hours in (row.get("age_hours") or {}).items():
            try:
                ages.setdefault(str(name), []).append(float(hours))
            except (TypeError, ValueError):
                continue
        commit = str(row.get("commit") or "")
        if commit:
            commits.append(commit)
        # Capability counters: the first entry is the baseline, the last is today. A counter that never moves is the
        # useful signal, so it is reported as a delta rather than as a number that looks like progress.
        for name, value in (row.get("capabilities") or {}).items():
            try:
                number = int(value)
            except (TypeError, ValueError):
                continue
            capability_first.setdefault(str(name), number)
            capability_last[str(name)] = number

    days = sorted({str(row.get("at") or "")[:10] for row in entries if row.get("at")})
    # Expected one entry per day; a day with no entry is a hole.
    stamp = today or time.strftime("%Y-%m-%d", time.gmtime())
    present = set(days)
    holes: list[str] = []
    if days:
        from datetime import date, timedelta

        try:
            # Today is excluded: tonight's snapshot arrives after the nightly, so counting today would
            # report a false hole every single morning.
            last = date.fromisoformat(stamp) - timedelta(days=1)
            first = date.fromisoformat(days[0])
            cursor = first
            while cursor <= last:
                if cursor.isoformat() not in present:
                    holes.append(cursor.isoformat())
                cursor += timedelta(days=1)
        except ValueError:
            holes = []
    return {
        "available": True,
        "nights": len(entries),
        "first": days[0] if days else "",
        "last": days[-1] if days else "",
        "holes": holes,
        "selfcheck_failed": totals["selfcheck_failed"],
        "selfcheck_total": totals["selfcheck_total"],
        "steps_ok": totals["steps_ok"],
        "steps_total": totals["steps_total"],
        "mean_age_hours": {name: round(sum(values) / len(values), 1)
                           for name, values in sorted(ages.items())},
        "commits": len(set(commits)),
        # A single entry has no delta; saying "Δ0" implies we measured a change and found none.
        "capabilities": ({name: {"now": value, "delta": value - capability_first.get(name, value)}
                          for name, value in capability_last.items()} if len(entries) > 1 else
                         {name: {"now": value, "delta": None} for name, value in capability_last.items()}),
    }
