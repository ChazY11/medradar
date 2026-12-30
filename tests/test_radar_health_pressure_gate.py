"""Round182: pressure gate defers only the heavy probe when host I/O PSI is high."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GATE = ROOT / "deploy" / "ops" / "radar_health_pressure_gate.py"
FRAGMENT = ROOT / "deploy" / "systemd" / "medradar-radar-health.service.d" / "30-io-pressure-gate.conf"
SAMPLE = "some avg10=42.65 avg60=42.10 avg300=45.72 total=419224114073\nfull avg10=30.29 avg60=32.76 avg300=30.93 total=270727839519\n"


def _module():
    spec = importlib.util.spec_from_file_location("radar_health_pressure_gate", GATE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_parse_kernel_some_avg10_and_missing_or_malformed_fail_open():
    gate = _module()
    assert gate.some_avg10(SAMPLE) == 42.65
    assert gate.some_avg10("full avg10=99.0 avg60=0") is None
    assert gate.some_avg10("some avg10=not-a-number") is None
    assert gate.some_avg10("some avg10=nan") is None
    assert gate.some_avg10("some avg10=-1") is None
    assert gate.decide("", 40.0) == (False, None)


def test_threshold_boundary_and_bad_threshold_fail_open():
    gate = _module()
    assert gate.decide("some avg10=39.99 avg60=99\n", 40.0) == (False, 39.99)
    assert gate.decide("some avg10=40.00 avg60=0\n", 40.0) == (True, 40.0)
    assert gate.decide(SAMPLE, 40.0) == (True, 42.65)
    assert gate.decide(SAMPLE, float("nan")) == (False, 42.65)
    assert gate.decide(SAMPLE, 0) == (False, 42.65)


def test_process_exit_codes_high_low_and_missing_pressure_file(tmp_path):
    high = tmp_path / "high"; high.write_text(SAMPLE, encoding="utf-8")
    low = tmp_path / "low"; low.write_text("some avg10=9.50 avg60=30\n", encoding="utf-8")
    base = dict(os.environ, MEDRADAR_HEALTH_MAX_IO_SOME_AVG10="40")
    def run(path):
        env = dict(base, MEDRADAR_HEALTH_PRESSURE_FILE=str(path))
        return subprocess.run([sys.executable, str(GATE)], env=env, capture_output=True, text=True, timeout=10)
    deferred = run(high)
    assert deferred.returncode == 1 and "defer:" in deferred.stdout and "42.65" in deferred.stdout
    allowed = run(low)
    assert allowed.returncode == 0 and "allow:" in allowed.stdout and "9.50" in allowed.stdout
    missing = run(tmp_path / "absent")
    assert missing.returncode == 0 and "PSI unavailable" in missing.stdout


def test_systemd_fragment_is_ascii_lf_and_only_gates_execution():
    raw = FRAGMENT.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw
    text = raw.decode("ascii")
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
    assert lines == ["[Service]", "Environment=MEDRADAR_HEALTH_MAX_IO_SOME_AVG10=40", "ExecCondition=/srv/medradar/radar-venv/bin/python /srv/medradar/ops/radar_health_pressure_gate.py"]
    assert "TimeoutStartSec" not in text
