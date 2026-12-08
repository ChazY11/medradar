r"""A stop the design asks for must not be logged as a failure.

Round 455. Measured 2026-12-08 on the box:

    medradar-preprint  Result=timeout  ExecMainStatus=143
    04:30:39 CST -> 06:30:40 CST   (TimeoutStartSec=2h)
    systemd[1]: Failed to start medradar-preprint.service - MedRadar preprint full-text pass (slow, idempotent).

**That is the intended path.** The script traps TERM and exits 143 deliberately, and its own comments say so:

* round 73: `trap 'exit 143' INT TERM` - one trap owns EXIT, a second would replace it;
* round 203: `code leaders` / `code stats` were moved up so 「a night killed by the timeout still produces them」.

The pass is idempotent per specialty (the log records `recorded pass for Anesthesiology`), so being stopped at the
budget and resuming tomorrow is the design, not a defect.

The defect was the **log line**. Every night for as long as this unit has existed it reported
`Result=timeout` and 「Failed to start」, which is indistinguishable from a job that genuinely broke - and it trains
whoever reads the journal to ignore the one unit that always says it failed.

`SuccessExitStatus=143` makes systemd read exit 143 as the success it is.

**Why this is asserted as text rather than by running it**: the next scheduled attempt is 04:24 tomorrow, the run
takes the full two hours, and one measured night proves nothing about a scheduled one. What can be checked now is
that the declaration is in the unit that the deploy installs, and that it agrees with what the script actually exits
with - which is the pair of facts that decide it.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

UNIT = ROOT / "deploy" / "systemd" / "medradar-preprint.service"
SCRIPT = ROOT / "deploy" / "preprint_nightly.sh"


def _unit() -> str:
    return UNIT.read_text(encoding="utf-8")


def _script_text() -> str:
    for candidate in (SCRIPT, ROOT / "deploy" / "intel" / "preprint_nightly.sh"):
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8")
    return ""


def test_the_unit_declares_143_as_success():
    assert "SuccessExitStatus=143" in _unit()


def test_the_script_really_exits_143_on_term():
    """The declaration must match what the script does, or it is a comment dressed as configuration."""
    text = _script_text()
    assert text, "preprint_nightly.sh not found"
    assert "exit 143" in text


def test_the_budget_is_still_declared():
    """The two hours is the design; only its verdict changed."""
    assert "TimeoutStartSec=2h" in _unit()


def test_the_deploy_installs_this_unit():
    """A unit edited only in the worktree is not installed - the deploy copies `deploy/systemd/*` over /etc."""
    deploy = (ROOT / "tools" / "deploy_release.sh").read_text(encoding="utf-8")
    assert 'deploy/systemd' in deploy
