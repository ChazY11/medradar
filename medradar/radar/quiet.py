"""A counter for the exceptions the page layer swallows.

Audit 16 counted 51 broad `except Exception` handlers in `pages.py` and said the honest position was "not proven
safe" rather than "known good". Fixing them by inspection is guesswork: most never fire, and the ones that do are
the interesting ones. So each site reports here when it swallows something, and the nightly turns the log into a
list ordered by how often it actually happened.

Rules:

* Never raise. A counter that can break a page is worse than the silence it measures.
* Cheap when idle: one dict increment.
* Write only when ``MEDRADAR_QUIET_LOG`` is set, and cap the file so a broken store cannot fill the disk.

The log is a JSON line per fire: ``{"site": "...", "error": "...", "count": N, "at": "..."}``. A path that fires
every request still writes one line per request; the nightly's summary aggregates by site, and the cap keeps the
file bounded between runs.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from typing import Any

#: Set to a file path to record; unset means count in memory only (tests, and the default).
LOG_ENV = "MEDRADAR_QUIET_LOG"

#: Lines kept in the file before it is trimmed to the newest half. 20,000 lines is weeks of a rare failure and
#: about 2 MB.
MAX_LINES = 20_000

_lock = threading.Lock()
_counts: dict[str, int] = {}
_examples: dict[str, str] = {}
_PATH: str | None = None


def note(site: str, error: BaseException | str) -> None:
    """Record that `site` swallowed `error`. Terminal: it never raises and returns nothing."""
    try:
        message = str(error) or type(error).__name__
    except Exception:  # noqa: BLE001 - str() on a hostile object can fail; the type name still says something
        message = "unprintable error"
    try:
        with _lock:
            _counts[site] = _counts.get(site, 0) + 1
            _examples.setdefault(site, message[:200])
            path = os.environ.get(LOG_ENV)
            if path:
                _append(path, site, message[:200], _counts[site])
    except Exception:  # noqa: BLE001 - instrumentation must never be the reason a page fails
        pass


def _append(path: str, site: str, message: str, count: int) -> None:
    line = json.dumps({"site": site, "error": message, "count": count,
                       "at": datetime.now(timezone.utc).isoformat(timespec="seconds")},
                      ensure_ascii=False)
    with open(path, "a", encoding="utf-8") as handle:
        handle.write(line + "\n")
        if count % 200 == 0:
            _trim(path)


def _trim(path: str) -> None:
    """Keep the newest half. Called every 200 writes for one site, so it is rare and cheap."""
    try:
        with open(path, encoding="utf-8") as handle:
            lines = handle.readlines()
        if len(lines) > MAX_LINES:
            with open(path, "w", encoding="utf-8") as handle:
                handle.writelines(lines[len(lines) // 2:])
    except OSError:
        pass


def counts() -> dict[str, int]:
    with _lock:
        return dict(_counts)


def examples() -> dict[str, str]:
    with _lock:
        return dict(_examples)


def summary() -> dict[str, Any]:
    """What /sources can show without exposing error text to the public."""
    with _lock:
        total = sum(_counts.values())
        return {"sites": len(_counts), "fires": total,
                "top": sorted(_counts.items(), key=lambda item: -item[1])[:8]}


def reset() -> None:
    """For tests, and for a nightly that wants a fresh window per day."""
    with _lock:
        _counts.clear()
        _examples.clear()
