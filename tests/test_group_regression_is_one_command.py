"""One command for the two judgements that must stay true about the ten group pages.

Round 291. Both already existed as tools and both were run by hand, with a tar upload between them. Measured
2026-12-05 on the box:

    basis_check         54 checks, 0 disagreements
    first_party_audit   10 pages, every bare count 0

`tools/group_regression.py` renders the ten pages from the store and runs both against the rendered files, so a
page that loses a link or drifts from the database fails one command instead of two manual steps.

**Rendering in-process rather than over HTTP is deliberate**, and the limit is named in the script: the group
hub is not deployed, and a check that can only see production would report "no pages" rather than "not
published". What this arrangement cannot catch is a defect in the *route* - whether `/company?q=` is wired to
the hub at all - and that stays `test_company_page_reaches_its_group`'s job.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "group_regression.py"


def _run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          cwd=str(ROOT), capture_output=True, text=True)


def test_a_missing_store_is_cannot_say_not_a_pass():
    done = _run("--db", "/nonexistent/reference.db")
    assert done.returncode == 3, done.stdout + done.stderr
    assert "cannot say" in done.stdout


def test_the_script_runs_both_checks():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "basis_check.py" in source, "the page-vs-store check is not wired in"
    assert "first_party_audit.py" in source, "the link check is not wired in"


def test_the_script_names_what_it_cannot_catch():
    """A limit that is not written down is a limit someone will mistake for coverage."""
    source = SCRIPT.read_text(encoding="utf-8")
    assert "route" in source
    assert "test_company_page_reaches_its_group" in source


def test_exit_codes_follow_the_house_convention():
    source = SCRIPT.read_text(encoding="utf-8")
    assert "return 1" in source and "return 3" in source and "return 0" in source
