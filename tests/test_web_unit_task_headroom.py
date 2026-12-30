"""The web unit must leave thread headroom for two uvicorn workers.

2026-12-30 08:38 CST: TasksMax=48 was the cgroup pids ceiling. Under a burst
of blocking page requests both workers' AnyIO thread pools reached it:
pids.peak=48, pids.events max=22, 20+ requests raised
"RuntimeError: can't start new thread" and returned 500 (9 /paper, 1
/scholar/similar), and one worker was respawned. 48 is below two workers'
own default 40-thread AnyIO capacity before loop/helper threads. Keep at
least 128 slots; 256 leaves room without lifting memory limits.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UNIT = ROOT / "deploy" / "systemd" / "medradar-radar-web.service"


def _tasks_max_seconds() -> int:
    text = UNIT.read_text(encoding="utf-8")
    values = re.findall(r"^TasksMax=(\d+)\s*$", text, flags=re.MULTILINE)
    assert len(values) == 1, f"expected exactly one numeric TasksMax, got {values}"
    return int(values[0])


def test_web_tasks_max_has_headroom_for_two_worker_thread_pools():
    value = _tasks_max_seconds()
    assert value >= 128, f"TasksMax={value} risks AnyIO thread exhaustion under a burst"
    assert value <= 512, f"TasksMax={value} is beyond the reviewed thread budget"


def test_thread_headroom_does_not_relax_memory_limits():
    text = UNIT.read_text(encoding="utf-8")
    assert re.search(r"^MemoryHigh=1000M\s*$", text, flags=re.MULTILINE)
    assert re.search(r"^MemoryMax=1100M\s*$", text, flags=re.MULTILINE)
