r"""A source that exists and never runs is not coverage.

Round 467. `docs/DATA_STRATEGY.md` lists 「网络 G … CONNECTED（round 383）」 and, in the same section, the open item
「`/voices` 采集不在定时器上」. Measured 2026-12-08:

    /srv/medradar/data/radar/voices/           one file: 2026-12-07.json
    grep -rl voices /etc/systemd/system/*      nothing

So the network G collector was built, ran **once by hand**, and had no scheduler. A capability described in the
strategy file as connected had not produced an item since the day it was written.

Two defects were measured while wiring it, and the second is the one this repository keeps rediscovering:

1. **no scheduler at all** - fixed by `medradar-voices.service` + `.timer` at 05:10, forty minutes clear of the
   preprint pass and before the 07:03 brief so the brief can use the result;
2. **the first `ExecStart` named `/srv/medradar/intel/voices_collect.sh`, which does not exist** - `ls` returned
   nothing, and the deploy copies `deploy/intel/*.sh` and `*.py` verbatim, so nothing would ever have created it.
   That is AGENTS.md's 「installed, enabled, scheduled, cannot start」 shape, and it fails silently for as long as
   nobody runs it once. The unit now calls the interpreter directly, and the collector lives in `deploy/intel/` where
   the install loop actually looks.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SERVICE = ROOT / "deploy" / "systemd" / "medradar-voices.service"
TIMER = ROOT / "deploy" / "systemd" / "medradar-voices.timer"
COLLECTOR = ROOT / "deploy" / "intel" / "voices_collect.py"
DEPLOY = ROOT / "tools" / "deploy_release.sh"


def test_a_timer_exists_for_the_voices_pass():
    """Measured: `grep -rl voices /etc/systemd/system/*` returned nothing."""
    assert TIMER.is_file()
    text = TIMER.read_text(encoding="utf-8")
    assert "OnCalendar=" in text
    assert "Unit=medradar-voices.service" in text


def test_the_unit_runs_a_file_that_the_deploy_installs():
    """The measured defect: `ExecStart` named a `.sh` that no loop creates."""
    service = SERVICE.read_text(encoding="utf-8")
    # The prose above the ExecStart quotes the old path on purpose; only the directive has to be right.
    directive = [line for line in service.splitlines() if line.startswith(("ExecStart=", "Documentation="))]
    assert not any("voices_collect.sh" in line for line in directive), directive
    assert "voices_collect.py" in service
    assert COLLECTOR.is_file(), "the collector must live where deploy/intel/* is installed from"


def test_the_deploy_installs_from_deploy_intel():
    deploy = DEPLOY.read_text(encoding="utf-8")
    assert 'deploy/intel/*.py' in deploy


def test_the_schedule_does_not_collide_with_the_others():
    """05:10 sits after the 04:20 preprint pass and before the 07:03 brief, so the brief can use a fresh voice."""
    text = TIMER.read_text(encoding="utf-8")
    assert "05:10:00" in text
    assert "Persistent=true" in text


def test_the_output_path_is_a_dated_file():
    """Round 467c. **systemd does not run ExecStart through a shell**, so a `date` substitution arrives literally.

    Measured 2026-12-08: `voices_collect.py: error: unrecognized arguments: +%Y-%m-%d).json`, exit 2, `Failed to start`.
    The collector already dates its own output, so the unit names no filename at all.
    """
    service = SERVICE.read_text(encoding="utf-8")
    directive = [line for line in service.splitlines() if line.startswith("ExecStart=")][0]
    assert "--out" not in directive, "no shell, no substitution - let the collector date its own file"
    assert "$(" not in directive
    # And the collector's own default must land in the dated voices directory.
    collector = COLLECTOR.read_text(encoding="utf-8")
    assert '"voices"' in collector and '"date"' in collector


def test_the_directory_belongs_to_the_service_user():
    """Round 467d. **The unit ran, fetched, and then could not write.** Measured 2026-12-08:

        PermissionError: [Errno 13] Permission denied: /srv/medradar/data/radar/voices/2026-12-08.json

    The directory was 
oot:root from a hand-made run in round 383, and the unit runs as medradar. Nothing in the
    deploy creates or owns this path - data/ is excluded from the tarball - so the fix is an operator chown, and
    this test exists to keep the requirement written down next to the unit that depends on it.
    """
    service = SERVICE.read_text(encoding="utf-8")
    assert "User=medradar" in service
    assert "/srv/medradar/data/radar/voices" in service, "the path the operator must own is named in the unit"
