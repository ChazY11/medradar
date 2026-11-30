"""Is today's public entry actually citable?

Why this is a verdict and not a sentence in a document
-----------------------------------------------------
`docs/radar/PUBLIC_ACCESS.md` records the measurement - 40 addresses in 24 hours, median interval 18.8 minutes - and a
reader had to remember it and apply it themselves. A rotating address is not a fact a person should have to recall; it is a
property of *today's* entry, and the page can say it.

The rule, stated wherever the verdict is used:

    changes in the last 24 hours <= MAX_CHANGES_24H  ->  citable
    otherwise                                        ->  not citable today

Twenty is chosen from the measurement, not from taste: a stable entry changes zero times, a free relay changed 39 in 24
hours. Anything between those two is a judgement, so the number is published and the page prints the count it saw.
"""

from __future__ import annotations

import os
import statistics
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

#: Above this many rotations in a day, the address cannot be handed to someone else. Measured 2026-11-30: 39 changes / 40
#: distinct addresses in 24 h on the free relay; a fixed entry would be 0.
MAX_CHANGES_24H = 20


def _rows(history_file: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        text = history_file.read_text(encoding="utf-8")
    except OSError:
        return out
    for line in text.splitlines():
        stamp, _, address = line.partition("\t")
        address = address.strip()
        if not stamp or not address:
            continue
        try:
            when = datetime.fromisoformat(stamp.strip())
        except ValueError:
            continue
        if when.tzinfo is None:
            when = when.replace(tzinfo=timezone.utc)
        out.append({"at": when, "url": address})
    out.sort(key=lambda row: row["at"])
    return out


def verdict(radar_dir: str | os.PathLike[str] | None = None, *, window_hours: float = 24.0,
            max_changes: int = MAX_CHANGES_24H, now: datetime | None = None) -> dict[str, Any]:
    """What the entry is worth today, with the numbers the answer rests on."""
    base = Path(radar_dir or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")
    rows = _rows(base / "public_url_history.tsv")
    if not rows:
        return {"available": False, "citable": None, "reason": "没有换址记录，无法判断", "changes": 0,
                "distinct": 0, "median_minutes": None, "window_hours": window_hours,
                "max_changes": max_changes}
    moment = now or datetime.now(timezone.utc)
    cutoff = moment - timedelta(hours=window_hours)
    inside = [row for row in rows if row["at"] >= cutoff]
    changes = len(inside)
    distinct = len({row["url"] for row in inside})
    gaps = [round((b["at"] - a["at"]).total_seconds() / 60, 1) for a, b in zip(inside, inside[1:])]
    median = round(statistics.median(gaps), 1) if gaps else None
    citable = changes <= max_changes
    if citable:
        reason = (f"最近 {window_hours:g} 小时换了 {changes} 次（上限 {max_changes}）——"
                  f"地址基本稳定，可以作为链接发出去")
    else:
        reason = (f"最近 {window_hours:g} 小时换了 {changes} 次（{distinct} 个不同地址，上限 {max_changes}）"
                  + (f"，中位间隔 {median:g} 分钟" if median is not None else "")
                  + "——这个入口今天不能引用给别人")
    return {"available": True, "citable": citable, "reason": reason, "changes": changes,
            "distinct": distinct, "median_minutes": median, "window_hours": window_hours,
            "max_changes": max_changes, "current": rows[-1]["url"] if rows else ""}


__all__ = ["MAX_CHANGES_24H", "verdict"]
