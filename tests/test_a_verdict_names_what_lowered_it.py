"""R37: "DEGRADED" is not an answer; "degraded because X warns MAJOR" is.

Measured 2026-12-11 on production, the product layer reported six checks and the state: DEGRADED. The payload's
`reasons` listed every non-PASS check, which put `source_throughput WARN MINOR` (a declared, reviewed vendor
silence) in the same list as `critical_sources WARN MAJOR`. Reading it, you cannot tell which one lowered the
state - so the operator reads all six and rebuilds the rule in their head, which is exactly what a verdict is
supposed to save them from.

`drivers()` names the subset that `verdict()` actually fired on, mirroring its rule rather than re-deriving the
state:

* UNHEALTHY -> the FAIL(s) with CRITICAL severity
* DEGRADED  -> all FAILs, plus WARNs at CRITICAL or MAJOR (FAILs first: that is the order you act in)
* HEALTHY / UNKNOWN -> nothing is a driver

`because()` renders them as one log-line sentence. The distinction the tests protect is the one that was wrong:
a WARN MINOR must not appear as a driver when a WARN MAJOR is what decided the state.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.health import (
    DEGRADED, FAIL, HEALTHY, PASS, SEVERITY_CRITICAL, SEVERITY_MAJOR, SEVERITY_MINOR, UNDETERMINED,
    UNHEALTHY, WARN, because, drivers, system_status)


def _check(name: str, status: str, severity: str) -> dict:
    return {"id": name, "status": status, "severity": severity, "detail": f"{name} detail", "observed": {}}


def test_a_warn_minor_does_not_appear_as_a_driver_while_a_warn_major_decides():
    checks = [_check("noise", WARN, SEVERITY_MINOR), _check("source", WARN, SEVERITY_MAJOR),
              _check("fine", PASS, SEVERITY_CRITICAL)]
    named = [item["id"] for item in drivers(checks, DEGRADED)]
    assert named == ["source"]
    assert "noise" not in named


def test_a_failure_outranks_a_warning_in_the_sentence():
    checks = [_check("warned", WARN, SEVERITY_MAJOR), _check("broke", FAIL, SEVERITY_MAJOR)]
    assert [item["id"] for item in drivers(checks, DEGRADED)] == ["broke", "warned"]
    assert because(drivers(checks, DEGRADED)) == "broke=FAIL(MAJOR), warned=WARN(MAJOR)"


def test_unhealthy_names_only_the_critical_failure():
    checks = [_check("minor_fail", FAIL, SEVERITY_MINOR), _check("core_fail", FAIL, SEVERITY_CRITICAL)]
    assert [item["id"] for item in drivers(checks, UNHEALTHY)] == ["core_fail"]


def test_a_healthy_verdict_has_no_drivers_and_an_empty_sentence():
    checks = [_check("a", PASS, SEVERITY_CRITICAL)]
    assert drivers(checks, HEALTHY) == []
    assert because([]) == ""


def test_an_undetermined_check_is_not_a_driver_by_itself():
    """UNKNOWN means evidence is missing; it explains the state only when the state is UNKNOWN."""
    checks = [_check("probe", UNDETERMINED, SEVERITY_MAJOR), _check("source", WARN, SEVERITY_MAJOR)]
    assert [item["id"] for item in drivers(checks, DEGRADED)] == ["source"]

# The payload wiring (erdict.drivers, erdict.because, and radar_health's top-level copy) is verified against
# the running service rather than through a stub ledger: system_status() needs the real schema (it joins
# observation by processing_state), and a stub rich enough to satisfy that would test the stub.
