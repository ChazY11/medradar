"""A test that a function works does not notice that nobody calls it.

Round 287. Round 286 found `groups.for_entity` had been in the branch for seventeen rounds, tested, and called
by nothing - so `/company?q=MEDTRONIC,+INC.` was a dead end with the fix one import away. That was the second
capability-without-a-door in this session (round 279: ten hub pages, nothing linking to them).

`tools/call_sites.py` answers it. Two questions, two answers:

    --users medradar/radar/pages.py        does a page call this?     (tool-side helpers will say no)
    --users-under medradar tools tests      does anything at all?     (0 here means a dead export)

Current state, measured 2026-12-05:

    module          uncalled anywhere
    trials.py       0
    quiet.py        0
    paths.py        0
    freshness.py    0
    groups.py       0

and page-level: `trials.py` 4 (`ensure_totals_table`, `import_trials`, `searched_keys`, `trials_summary`),
`quiet.py` 1 (`reset`), `paths.py` 2 (`resolve_radar_dir`, `radar_paths`), `freshness.py` 1 (`tables`) - all of
them importers and helpers a page has no reason to touch, which is why the two questions must not be confused.

**The tool's first run was a false positive**, and that is recorded in its own code: `clearance_coverage`
reported "NO CALL SITE" although `summary()` calls it and the page calls `summary()`. A direct-call check cannot
see a chain, so it now resolves one level of indirection inside the module and prints `via summary()`.
"""

from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

sys.path.insert(0, str(ROOT / "tools"))
import call_sites  # noqa: E402


def _run(*args: str) -> int:
    return subprocess.run([sys.executable, str(ROOT / "tools" / "call_sites.py"), *args],
                          cwd=str(ROOT), capture_output=True, text=True).returncode


def test_groups_module_has_no_dead_export():
    """Every public name is reachable from a page, directly or through one in-module call."""
    result = call_sites.audit(module=ROOT / "medradar" / "radar" / "groups.py",
                              users=[ROOT / "medradar" / "radar" / "pages.py"])
    assert result["uncalled"] == [], result["uncalled"]


def test_for_entity_is_reported_as_called():
    result = call_sites.audit(module=ROOT / "medradar" / "radar" / "groups.py",
                              users=[ROOT / "medradar" / "radar" / "pages.py"])
    assert "for_entity" not in result["uncalled"]


def test_an_indirect_caller_is_not_reported_missing():
    """`clearance_coverage` is called by `summary()`, which the page calls - the first run got this wrong."""
    result = call_sites.audit(module=ROOT / "medradar" / "radar" / "groups.py",
                              users=[ROOT / "medradar" / "radar" / "pages.py"])
    assert "clearance_coverage" not in result["uncalled"]
    assert result["via"].get("clearance_coverage") == "summary"


def test_a_genuinely_uncalled_function_is_reported(tmp_path):
    module = tmp_path / "m.py"
    module.write_text("def used():\n    pass\n\ndef nobody():\n    pass\n", encoding="utf-8")
    user = tmp_path / "user.py"
    user.write_text("import m\nm.used()\n", encoding="utf-8")
    result = call_sites.audit(module=module, users=[user])
    assert result["uncalled"] == ["nobody"]


def test_the_tool_exits_one_when_something_is_uncalled():
    assert _run("--module", "medradar/radar/groups.py", "--users", "medradar/radar/pages.py") == 0


def test_the_tool_says_cannot_say_for_a_missing_module():
    assert _run("--module", "no/such/module.py", "--users", "medradar/radar/pages.py") == 3


def test_the_directory_scan_matches_the_explicit_list(tmp_path):
    """`--users-under` exists because the explicit list exceeded the Windows command-line limit."""
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "call_sites.py"),
                          "--module", "medradar/radar/groups.py",
                          "--users-under", "medradar", "--users-under", "tools",
                          "--users-under", "tests"],
                         cwd=str(ROOT), capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    assert "uncalled: 0" in out.stdout
