#!/usr/bin/env python3
"""Bounded, frequent WAL guard for the radar SQLite database.

Measured on production 2026-12-30: the old every-5-minute / 200 MB guard saw
WAL 193.1 MB at 22:45:51 and skipped it; an events burst grew WAL to
1,000,331,912 bytes by 22:47:56 while free disk fell to 2.7 GB. The next
scheduled guard was 22:50:51. After the writer finished, the same
wal_checkpoint(TRUNCATE) reclaimed 954 MB in four seconds.

This version keeps the same safe checkpoint semantics but watches earlier
(128 MiB) and more often (timer drop-in: 1 min). A busy result is a normal
transient state: it logs what SQLite reported, leaves the WAL in place, and
lets the next cadence retry. Only an actual SQLite error returns non-zero.
The guard never kills a writer or reader, never changes PRAGMA settings in the
database file, and never deletes the WAL file itself.
"""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import sqlite3
from typing import Sequence

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"
DEFAULT_THRESHOLD_MB = 128.0
DEFAULT_BUSY_TIMEOUT_MS = 15_000


def wal_bytes(path: Path) -> int:
    """Exact existing WAL bytes, or 0 when absent. Decisions use this, never rounded logs."""
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0


def size_mb(path: Path) -> float:
    """WAL size in MiB rounded to 0.1 for human logs only."""
    return round(wal_bytes(path) / 1048576, 1)


def run_guard(db_path: str | os.PathLike[str], *, threshold_mb: float = DEFAULT_THRESHOLD_MB,
              busy_timeout_ms: int = DEFAULT_BUSY_TIMEOUT_MS) -> dict[str, object]:
    """Checkpoint only when the current WAL size reaches threshold; never raises SQLite errors."""
    if not math.isfinite(threshold_mb) or threshold_mb <= 0:
        raise ValueError("threshold_mb must be finite and positive")
    if busy_timeout_ms < 0:
        raise ValueError("busy_timeout_ms must be non-negative")
    db = Path(db_path)
    wal = Path(str(db) + "-wal")
    before_bytes = wal_bytes(wal)
    before = round(before_bytes / 1048576, 1)
    result: dict[str, object] = {
        "db": str(db), "wal": str(wal), "threshold_mb": threshold_mb,
        "before_bytes": before_bytes, "after_bytes": before_bytes,
        "before_mb": before, "after_mb": before, "action": "skip",
        "busy": None, "checkpoint": None, "error": None,
    }
    if before_bytes < threshold_mb * 1048576:
        return result
    con: sqlite3.Connection | None = None
    try:
        con = sqlite3.connect(str(db), timeout=busy_timeout_ms / 1000.0)
        con.execute(f"PRAGMA busy_timeout={int(busy_timeout_ms)}")
        row = con.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if row is None or len(row) < 3:
            raise RuntimeError("wal_checkpoint returned no status row")
        status = [int(value) for value in row[:3]]
        result["checkpoint"] = status
        result["busy"] = status[0]
        result["action"] = "truncated" if status[0] == 0 else "deferred_busy"
    except Exception as exc:  # noqa: BLE001 - surface a typed log and fail the oneshot
        result["action"] = "error"
        result["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        if con is not None:
            con.close()
        after_bytes = wal_bytes(wal)
        result["after_bytes"] = after_bytes
        result["after_mb"] = round(after_bytes / 1048576, 1)
    return result


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--threshold-mb", type=float, default=DEFAULT_THRESHOLD_MB)
    parser.add_argument("--busy-timeout-ms", type=int, default=DEFAULT_BUSY_TIMEOUT_MS)
    args = parser.parse_args(argv)
    if not math.isfinite(args.threshold_mb) or args.threshold_mb <= 0 or args.busy_timeout_ms < 0:
        parser.error("threshold must be finite/positive and busy timeout non-negative")
    result = run_guard(args.db, threshold_mb=args.threshold_mb, busy_timeout_ms=args.busy_timeout_ms)
    action = result["action"]
    if action == "skip":
        print(f"wal_guard: wal {result['before_mb']} MB below {args.threshold_mb} MB")
        return 0
    if action == "truncated":
        print(f"wal_guard: {result['before_mb']} MB -> {result['after_mb']} MB checkpoint={tuple(result['checkpoint'])}")
        return 0
    if action == "deferred_busy":
        print(f"wal_guard: busy: {result['before_mb']} MB -> {result['after_mb']} MB checkpoint={tuple(result['checkpoint'])}; next cadence retries")
        return 0
    print(f"wal_guard: checkpoint error {result['error']}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
