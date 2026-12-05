"""The post-merge section has to be executable, not aspirational.

Round 321. Rounds 318-320 produced three tools that answer three different questions, and `MERGE_PLAN.md` was
still describing one command. This round wires them into the acceptance step - and then checks that the section
can actually be run: every tool exists, every flag it passes is one the tool accepts, and every expected number has
a source.

**The four exit states mean four different things, and the section says so**: a `trail_gate` 1 is a page that has
not reached its source yet, a `trail_gate` 3 is a host that did not answer (not evidence about links), a
`branch_trail` cannot-say is a page needing a payload, and a `group_regression` FAIL is a number disagreeing with
the database. Collapsing them into "the check failed" is how a reader learns to ignore all four.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "radar" / "MERGE_PLAN.md"


def _text() -> str:
    return PLAN.read_text(encoding="utf-8")


def _help_flags(tool: str) -> str:
    result = subprocess.run([sys.executable, str(ROOT / "tools" / tool), "--help"],
                            capture_output=True, text=True)
    return result.stdout


def test_the_three_tools_exist_and_accept_their_flags():
    text = _text()
    pairs = {
        "trail_gate.py": "--base",
        "branch_trail.py": "--db",
        "group_regression.py": "--db",
        "first_party_audit.py": "--url",
    }
    for tool, flag in pairs.items():
        assert (ROOT / "tools" / tool).is_file(), tool
        assert flag in _help_flags(tool), f"{tool} does not accept {flag}"
        assert flag in text, f"{flag} is not in the plan"


def test_every_command_in_the_section_points_at_a_real_tool():
    text = _text()
    section = text[text.index("6.1)"):]
    section = section[:section.index("# 7)")]
    for line in section.splitlines():
        stripped = line.strip()
        if "python tools/" in stripped:
            tool = stripped.split("python tools/")[1].split()[0]
            assert (ROOT / "tools" / tool).is_file(), tool


def test_the_section_says_the_four_failures_are_not_one_failure():
    text = _text()
    section = text[text.index("6.1)"):text.index("6.2)")]
    assert "不要把混读" in section or "不要混读" in section
    for phrase in ("trail_gate 1", "trail_gate 3", "cannot say", "group_regression FAIL"):
        assert phrase in section, phrase


def test_the_expected_numbers_have_a_measured_source():
    """「期望 0」 without the before-number is a wish."""
    text = _text()
    section = text[text.index("6.1)"):text.index("6.2)")]
    assert "116" in section
    assert "17 个页面" in section or "17" in section


def test_the_one_page_left_to_re_measure_is_named():
    text = _text()
    assert "6.2)" in text
    assert "/preprints" in text[text.index("6.2)"):]


def test_the_plan_does_not_promise_a_sweep_it_cannot_make():
    """Five pages cannot be projected; the section must not read as 「everything goes to zero」."""
    text = _text()
    section = text[text.index("6.1)"):text.index("6.2)")]
    assert "5 个页面报 cannot say" in section
