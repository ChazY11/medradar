"""The merge plan must be in the repository, and must say that its own numbers age.

Rounds 93-94. The plan lived outside the checkout - at `map-proto/MERGE_PLAN.md`, beside the worktree
rather than in it - and carried three different commit counts at once: 48 in the header, 34 in a section
heading, 80 in reality. A checklist that only exists on one machine is the same delivery failure as a fix
that only exists in a worktree, and it is worse in one way: the person who needs it is the one who does
not have it.

Deliberately **not** tested: whether the counts are current. They change with every commit, so a test on
them would be red most of the time and green only by coincidence - which teaches people to ignore it. What
is tested is that the file is present and that it still carries the warning telling a reader to re-measure.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "radar" / "MERGE_PLAN.md"


def test_the_merge_plan_is_in_the_repository():
    assert PLAN.is_file(), (
        "docs/radar/MERGE_PLAN.md is missing - a merge checklist that lives outside the checkout "
        "cannot be followed by anyone else")


def test_the_plan_tells_the_reader_its_counts_age():
    text = PLAN.read_text(encoding="utf-8")
    assert "这份计划会过期" in text, (
        "the plan lost the note saying its counts age - without it a reader treats yesterday's "
        "commit count as today's")
    assert "git rev-list --count" in text
    assert "git diff --name-only" in text


def test_the_plan_is_reachable_from_the_entry_point():
    """AGENTS.md is where a session with no chat history starts, so the row has to be there."""
    agents = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert "docs/radar/MERGE_PLAN.md" in agents, (
        "AGENTS.md does not point at the merge plan, so a fresh session will not find it")
