r"""There are two collectors on the box and only one of them is live.

Round 486. Measured 2026-12-08 while asking the founder's question — 「修了之后必须问：谁跑它、从哪儿跑」 — about the
day's `-L` fix:

    /srv/medradar/intel/daily_collect.py             -sSL: 0     ← stale copy, NOT used
    /srv/medradar/radar/app/tools/daily_collect.py   -sSL: 1     ← the one the timer runs

`deploy/intel/daily_brief.sh` line 19 is `exec … /srv/medradar/radar/app/tools/daily_collect.py`, so the timer is
correct, and round 366's comment above that line says why the indirection exists:

    Round 366. This ran `/srv/medradar/intel/daily_collect.py`, a **copy** taken from `deploy/intel/` at the moment
    that file was created. Measured 2026-12-06: a fix to `tools/daily_collect.py` did not reach the box…

So the defect was fixed once and the old copy was left in place. It is harmless today and it is a trap: a session that
greps for `daily_collect.py`, finds the first one under `/srv/medradar/intel/`, and runs it gets **round 482b's redirect
fix missing** with no error at all.

**A guard, not a deletion** — the file may exist for a reason I cannot see from the repository, and removing a file on
the box is the deploy's business. What the repository can assert is that nothing points at it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "deploy" / "intel" / "daily_brief.sh"


def test_the_timer_runs_the_collector_inside_the_release():
    """The measured difference between the two files is the fix itself: `-sSL` on one, not the other."""
    runner = RUNNER.read_text(encoding="utf-8")
    execs = [line for line in runner.splitlines() if line.strip().startswith("exec ")]
    assert execs, "the runner must exec something"
    target = execs[-1]
    assert "/srv/medradar/radar/app/tools/daily_collect.py" in target, target
    assert "/srv/medradar/intel/daily_collect.py" not in target, "that copy is stale; round 366 measured it"


def test_nothing_in_the_repository_points_at_the_copy():
    """A second copy of a 1,500-line collector is a trap; nothing should reference it."""
    offenders: list[str] = []
    for path in list((ROOT / "deploy").rglob("*.sh")) + list((ROOT / "deploy").rglob("*.service")):
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            if line.strip().startswith("#"):
                continue
            if "/srv/medradar/intel/daily_collect.py" in line:
                offenders.append(f"{path.name}: {line.strip()[:80]}")
    assert offenders == [], offenders


def test_the_collector_lives_where_the_runner_looks():
    assert (ROOT / "tools" / "daily_collect.py").is_file()


def test_the_runner_names_the_release_path_not_a_bare_name():
    """A bare `python daily_collect.py` would resolve against the working directory, which is how round 366 broke."""
    target = [line for line in RUNNER.read_text(encoding="utf-8").splitlines()
              if line.strip().startswith("exec ")][-1]
    assert re.search(r"/srv/medradar/[a-z/]+/tools/daily_collect\.py", target), target
