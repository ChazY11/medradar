"""The watchdog must not restart a service that is merely starved of CPU.

Round 133 (hardening 5/30), measured on the box: `/healthz` failed six minutes in a row, the watchdog restarted the service, the stop timed out
and systemd SIGKILLed it - 25 seconds of `000` for readers - and immediately after the restart the site answered in 0.003-0.075 s. So the restart
fixed nothing: the app was not wedged, the 2-vCPU box was busy with the web process (150 % quota), the intel pipeline, cloudflared and the health
checks at once.

The distinction this encodes: **"cannot get CPU" is not "is dead"**. A restart is the right answer to a wedged process and the wrong answer to
contention, and the watchdog can tell them apart by asking the box how loaded it is.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "deploy" / "ops" / "medradar_watchdog.sh"

# 这个脚本是 POSIX sh；Windows 开发机上没有 sh，跳过的理由要写清，别让人以为它通过了。
pytestmark = pytest.mark.skipif(shutil.which("sh") is None, reason="需要 POSIX sh（Windows 开发机没有）")


def _run(tmp_path: Path, *, max_load: str) -> tuple[int, str, str]:
    state = tmp_path / "fails"
    env = {
        **os.environ,
        "MEDRADAR_WATCHDOG_URL": "http://127.0.0.1:9/",  # nothing listens: the check always fails
        "MEDRADAR_WATCHDOG_STATE": str(state),
        "MEDRADAR_WATCHDOG_MAX_LOAD": max_load,
    }
    proc = subprocess.run(["sh", str(SCRIPT)], env=env, capture_output=True, text=True, timeout=120)
    return proc.returncode, str(state), (state.read_text().strip() if state.exists() else "")


def test_a_busy_box_does_not_count_as_a_failure(tmp_path):
    # max_load far below any real load1: the box is "busy", so the failure must not be counted
    code, state, counter = _run(tmp_path, max_load="0.001")
    assert code == 0, code
    assert counter == "", f"盒子忙时不该累加失败计数，实际 {counter!r}"


def test_a_quiet_box_still_counts_the_failure(tmp_path):
    # max_load far above any real load1: the failure is real and counted
    code, state, counter = _run(tmp_path, max_load="999")
    assert code == 0, code
    assert counter == "1", f"盒子不忙时失败必须计数，实际 {counter!r}"
