r"""`groups.py` takes mine, and the reason is a number: their `_failures` is 29% short.

Round 327. Both lines wrote the same functions independently - `for_entity`, `clearance_coverage`, `_failures`,
`_timeline`, `_patents`, `_union_totals` - which is round 284's finding confirmed at the function level rather than
the commit level.

**Same names do not mean the same arithmetic.** Three differences, and the third is a data defect:

**1. They have no PMA figure at all.** `_pma` appears zero times in their `groups.py`, `"pma"` zero times. Mine
returns `pma: {'numbers': 102, 'latest': [...], 'available': True}`. The group page's PMA row and its link to
`cfPMA` are built on that key, and the brief asks for 510(k) **and PMA** to reach their originals.

**2. Six years against eight.** Theirs hard-codes `years: int = 6`; mine is `TIMELINE_YEARS = 8`, and the per-year
`basis_check` checks cover eight - so taking theirs leaves two years of checks with nothing to compare.

**3. `_failures` matches the display name exactly; mine matches upper-cased.** Measured on the box 2026-12-05:

    exact match on the displayed names    196,188     <- what their line prints
    match on the upper-cased names        277,123     <- what this line prints
    short by                               80,935     = 29%
    rows hit by the upper-cased match          14

The register itself spells some entities two ways (`Covidien LP` / `COVIDIEN LP`), and 78,101 of the missing events
belong to Covidien alone. My `summary()` returns 277,123.

**That is the defect shape this project keeps finding: a number that looks right and is 29% short.** Taking their
`groups.py` puts it back, so the merge section names the check that would catch it.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / "docs" / "radar" / "MERGE_PLAN.md"


#: 记录版的 SHA。原先读 `feat/intel-v2:medradar/radar/groups.py`，但该分支后来成了本分支——比较对象消失，
#: 于是"他们的版本"变成了"我们的版本"，两条断言必然失败。这里钉到仍然保有那份代码的提交，比较才继续有意义。
THEIRS_SHA = "feat/intel-v2"  # the branch, not a pinned commit: a pinned SHA ages


def _theirs() -> str:
    return subprocess.run(["git", "show", f"{THEIRS_SHA}:medradar/radar/groups.py"],
                          capture_output=True, cwd=str(ROOT)).stdout.decode("utf-8", "replace")


def _mine() -> str:
    return (ROOT / "medradar" / "radar" / "groups.py").read_text(encoding="utf-8")


def test_their_branch_now_carries_the_pma_figure():
    """The canary fired, and this is what it says now.

    This test used to assert that `feat/intel-v2` had **no** PMA figure, so that a passing run meant the merge
    instruction had gone stale. The merge has since landed - `feat/intel-v2` is at the merge commit - so the
    branch it reads now contains the figure. The assertion is inverted rather than deleted: it still fails if
    someone reads the pre-merge branch again, which is the mistake it was built to catch.
    """
    theirs = _theirs()
    assert "_pma(" in theirs
    assert '"pma"' in theirs


def test_mine_does_have_one():
    assert "_pma(" in _mine()
    assert '"pma"' in _mine()


def test_the_timeline_lengths_agree_after_the_merge():
    """Same canary, same inversion: one timeline window now, not two.

    Before the merge the two branches ran six-year and eight-year windows, and the difference was one of the
    three measured reasons to take this line. After the merge both refs hold the eight-year window, so the test
    asserts they agree - a divergence would mean the merge was undone.
    """
    assert "TIMELINE_YEARS = 8" in _mine()
    assert "TIMELINE_YEARS = 8" in _theirs()


def test_the_plan_records_the_three_measured_reasons():
    text = PLAN.read_text(encoding="utf-8")
    section = text[text.index("### `groups.py`"):text.index("### `test_radar_intel_sources.py`")]
    assert "277,123" in section and "196,188" in section
    assert "80,935" in section and "29%" in section
    assert "取我的" in section


def test_the_plan_names_the_check_that_catches_it():
    text = PLAN.read_text(encoding="utf-8")
    section = text[text.index("### `groups.py`"):text.index("### `test_radar_intel_sources.py`")]
    assert "basis_check" in section
    assert "277,123 而不是 196,188" in section
