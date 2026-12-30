#!/usr/bin/env python3
"""Fail-open I/O pressure gate for the heavy radar-health probe.

Measured on production 2026-12-30: two consecutive 150 s probes were killed by
systemd under sustained host I/O pressure while web stayed healthy. They were
holding a long SQLite read snapshot and adding disk contention. This condition
script only decides whether the heavy probe should start now: it is not a
health verdict and never touches the database.

Exit 0: start the probe (pressure below threshold, or PSI unavailable).
Exit 1: defer this run; systemd skips ExecStart without failing the unit.
"""
from __future__ import annotations

import math
import os
from pathlib import Path

DEFAULT_PRESSURE_FILE = "/proc/pressure/io"
DEFAULT_MAX_SOME_AVG10 = 40.0


def some_avg10(text: str) -> float | None:
    """Return the kernel PSI `some avg10=...` value, or None if unavailable."""
    for line in str(text or "").splitlines():
        parts = line.split()
        if not parts or parts[0] != "some":
            continue
        for token in parts[1:]:
            if token.startswith("avg10="):
                try:
                    value = float(token.split("=", 1)[1])
                except (TypeError, ValueError):
                    return None
                return value if math.isfinite(value) and value >= 0 else None
    return None


def decide(text: str, threshold: float) -> tuple[bool, float | None]:
    """Return (defer?, observed_avg10). Missing/malformed PSI fails open."""
    value = some_avg10(text)
    if value is None or not math.isfinite(threshold) or threshold <= 0:
        return False, value
    return value >= threshold, value


def _threshold() -> float:
    raw = os.environ.get("MEDRADAR_HEALTH_MAX_IO_SOME_AVG10", str(DEFAULT_MAX_SOME_AVG10))
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return DEFAULT_MAX_SOME_AVG10
    return value if math.isfinite(value) and value > 0 else DEFAULT_MAX_SOME_AVG10


def main() -> int:
    path = Path(os.environ.get("MEDRADAR_HEALTH_PRESSURE_FILE", DEFAULT_PRESSURE_FILE))
    threshold = _threshold()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        print(f"radar_health_pressure_gate: allow: PSI unavailable ({type(error).__name__})")
        return 0
    defer, value = decide(text, threshold)
    if value is None:
        print("radar_health_pressure_gate: allow: PSI value unavailable")
        return 0
    if defer:
        print(f"radar_health_pressure_gate: defer: io some avg10={value:.2f} >= {threshold:.2f}; next timer retries")
        return 1
    print(f"radar_health_pressure_gate: allow: io some avg10={value:.2f} < {threshold:.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
