"""Production radar-health probe must remain bounded under I/O pressure."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRAGMENT = ROOT / "deploy" / "systemd" / "medradar-radar-health.service.d" / "20-bounded-time.conf"


def test_radar_health_timeout_fragment_is_bounded_and_ascii_lf():
    raw = FRAGMENT.read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf")
    assert b"\r\n" not in raw
    text = raw.decode("ascii")
    lines = [line.strip() for line in text.splitlines() if line.strip() and not line.startswith("#")]
    assert lines == ["[Service]", "TimeoutStartSec=150s", "TimeoutStopSec=20s"]


def test_timeout_values_bound_the_incident_reader_but_allow_normal_runs():
    service = dict(line.split("=", 1) for line in FRAGMENT.read_text(encoding="ascii").splitlines() if "=" in line and not line.startswith("#"))
    assert service["TimeoutStartSec"] == "150s"
    assert service["TimeoutStopSec"] == "20s"
    # Measured normal probes 20-98s; incident reader hung 325s.
    assert 98 < 150 < 325
    assert 0 < 20 < 150
