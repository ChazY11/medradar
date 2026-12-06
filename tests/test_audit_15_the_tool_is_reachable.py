r"""Audit 15/20 - a tool nobody can find is a tool nobody runs.

Round 14 built `tools/anchor_check.py`. This round asked the standing question: **who runs it, and from where?**

Measured 2026-12-06:

    tools/*.py                        116 files
    an index of them                  **none** (no tools/README.md, docs/tools.md, tools/INDEX.md)
    `anchor_check` in any .md         **zero mentions**
    tests that assert a tool is named **none** - three test files assert that the tools a document *does* name exist

So a new tool joins 115 others in a directory with no index, reachable only by someone who already knows its name.
That is the 「修了之后谁跑它」 question in its purest form: the code was correct and nothing would ever call it.

**The finding is not about `anchor_check` specifically** - it is that `tools/` has no entry point at all, so every
tool added to it inherits the same invisibility.

The repair that costs least and reaches furthest: put it where a session with no chat history actually starts.
`AGENTS.md` says of itself 「It is the entry point for any agent... written so that a session with no chat history can
resume correctly from the repository alone」, so a rule there is read before the first edit of any round.

**And the rule carries the measurement**, because 「use the tool」 without the numbers is the same apology this audit
keeps finding:

    pages.py is 12,090 lines with 265 functions
      12 branches open body = f + three quotes
      26 open return {
     193 open <p class="small muted">

with both failure modes named — two matches land on the wrong function, and one match can still be in the wrong
function.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / "AGENTS.md"
TOOL = ROOT / "tools" / "anchor_check.py"


def _text() -> str:
    return AGENTS.read_text(encoding="utf-8")


def test_the_entry_point_document_names_the_tool():
    """AGENTS.md is read first; a tool named nowhere else is at least reachable from there."""
    assert "tools/anchor_check.py" in _text()


def test_the_rule_carries_the_measurement_rather_than_an_adjective():
    text = _text()
    assert "12,090 lines" in text
    assert "265 functions" in text


def test_both_failure_modes_are_named():
    text = _text()
    assert "two matches" in text
    assert "uniqueness is not location" in text


def test_the_exit_codes_are_documented_where_the_tool_is_named():
    text = _text()
    assert "`0` unique" in text and "`1` ambiguous" in text and "`2` absent" in text


def test_the_tool_it_names_exists():
    assert TOOL.exists()


def test_the_rule_says_when_to_reach_for_it():
    text = _text()
    assert "over ~500 lines" in text
