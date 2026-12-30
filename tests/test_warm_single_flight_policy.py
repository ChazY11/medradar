r"""Warm-up must leave one web worker for readers: single-flight policy and timeout."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNIT = ROOT / "deploy" / "ops" / "medradar-warm.service"


def _directives(name):
    return [line.split("=", 1)[1].strip() for line in UNIT.read_text(encoding="utf-8").splitlines()
            if line.startswith(name + "=")]


def test_warm_unit_runs_one_page_request_at_a_time():
    starts = [line for line in UNIT.read_text(encoding="utf-8").splitlines() if line.startswith("ExecStart=")]
    assert len(starts) == 1
    assert starts[0].endswith("tools/warm_pages.py --jobs 1")
    assert "--jobs 2" not in starts[0]
    assert "--jobs 4" not in starts[0]


def test_effective_timeout_is_long_enough_for_serial_warm_not_overridden_by_stale_value():
    values = _directives("TimeoutStartSec")
    assert values and values[-1] == "900"
    # systemd uses the last assignment; a stale later 300 silently shortened the ceiling.
    assert int(values[-1]) >= 900
    assert "Round 205" in UNIT.read_text(encoding="utf-8")


def test_idle_io_and_cpu_limits_are_kept_alongside_single_flight():
    text = UNIT.read_text(encoding="utf-8")
    assert _directives("IOSchedulingClass")[-1] == "idle"
    assert _directives("Nice")[-1] == "10"
    assert _directives("CPUQuota")[-1] == "50%"
    assert _directives("CPUWeight")[-1] == "50"


def test_timer_and_readiness_dependencies_stay_enabled():
    text = UNIT.read_text(encoding="utf-8")
    assert "PartOf=medradar-radar-web.service" in text
    assert "SuccessExitStatus=0 1" in text
    assert "ExecStartPre=-/bin/sh -c" in text and "/healthz" in text
    timer = (ROOT / "deploy" / "ops" / "medradar-warm.timer").read_text(encoding="utf-8")
    assert "OnUnitActiveSec=9min" in timer and "Unit=medradar-warm.service" in timer
