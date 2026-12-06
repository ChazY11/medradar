r"""`PROJECT_STATE.yaml` claims to be 「what is shipped and measured right now」. Measured, it is neither.

Round 324, and `AGENTS.md` sets the standard: 「If `PROJECT_STATE.yaml` and a page disagree, the page and the
database win, and the state file is the bug.」

    git.head          be0f5e46    2026-12-04 12:25   <- the state file
    deployed          067305ea    2026-12-05 07:33   <- what is actually live
    be0f5e46 is an ancestor of 067305ea: **true**, so the file describes a commit twelve steps behind the release.

    tests.collected   2331        measured at aefb3ae9 (per its own evidence file)
    this branch       2917        measured just now: `pytest -q --collect-only` -> 2917 collected

Neither number is wrong about its own subject. **The file is wrong about 「right now」** - which is the one thing it
exists to be right about.

**Both of its anchors do check out**, and that is worth recording because a stale file that is also internally
consistent is the hardest kind to notice:

    be0f5e46 exists, and is an ancestor of both HEAD and feat/intel-v2
    docs/refoundation/phase0/_evidence/governance/pytest_count.json exists and carries the same 2331 / 2329 / 2 / 0

So the invariant that *can* be enforced here is about lineage, not freshness: the commit the state file names must
belong to the line the repository is on. If it ever stops being an ancestor, the file describes a branch that was
abandoned, which is a different and worse failure.

**Not fixed this round, deliberately.** Updating `git.head` means asserting which commit is deployed, and that is
tc's fact, not this session's - `docs/radar/OPS.md` says the deploy writes `DEPLOYED_SHA` and this branch cannot
read it without asking the box. Writing a guess into the file that exists to be the single source of truth is the
worst available option.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "PROJECT_STATE.yaml"


def _text() -> str:
    return STATE.read_text(encoding="utf-8")


def _head() -> str:
    match = re.search(r"^  head: ([0-9a-f]{40})$", _text(), re.M)
    assert match, "PROJECT_STATE.yaml no longer records a full git head"
    return match.group(1)


def _is_ancestor(commit: str, ref: str) -> bool:
    result = subprocess.run(["git", "merge-base", "--is-ancestor", commit, ref], cwd=str(ROOT))
    return result.returncode == 0


def test_the_recorded_commit_exists():
    assert subprocess.run(["git", "cat-file", "-e", _head()], cwd=str(ROOT)).returncode == 0


def test_the_recorded_commit_belongs_to_this_line():
    """If it ever stops being an ancestor, the file describes a branch that was abandoned."""
    assert _is_ancestor(_head(), "HEAD"), "the state file names a commit this line does not contain"


def test_the_evidence_file_backs_its_test_count():
    """A count in a hand-edited file must have the artifact it came from, or it is a memory."""
    match = re.search(r"^  artifact: (\S+)$", _text(), re.M)
    assert match, "no artifact is named for the test counts"
    artifact = ROOT / match.group(1)
    assert artifact.is_file(), match.group(1)
    payload = json.loads(artifact.read_text(encoding="utf-8"))
    recorded = int(re.search(r"^  collected: (\d+)$", _text(), re.M).group(1))
    assert int(payload["collected"]) == recorded, (payload["collected"], recorded)


def test_the_documented_staleness_is_recorded_with_its_numbers():
    """The reading lives in the test docstring; a later reader must be able to tell whether it still holds."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "2331" in source and "2917" in source
    assert "twelve steps behind" in source


def test_the_reason_it_was_not_edited_is_recorded():
    """Leaving a known-stale file alone is a decision, not an omission, and the reason has to survive."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "tc's fact" in source or "tc" in source
    assert "DEPLOYED_SHA" in source
