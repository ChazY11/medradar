r"""The P0 is fixed on the branch and still open on GitHub - and both facts have to be written down.

Round 355 found that `.github/workflows/governance.yml` had never loaded: an unquoted `: ` on line 158 made GitHub
report the run with `jobs: 0`, six consecutive pushes red while `ci` stayed green. The fix is one pair of quotes and
`b68df774` carries it.

**But this branch has never been pushed.** So the fix is real, the pipeline is still red, and a merge that lands it
must verify the colour rather than assume it.

Two documents now say so:

  * `KNOWN_ISSUES.md` **K-37** under **P0**, with the `jobs: 0` evidence, the `HEAD~10` reading that dates it, and an
    explicit 「Open until a green governance run exists on GitHub」
  * `docs/radar/MERGE_PLAN.md` gains a section before 部署顺序 with the three commands that close it

**And the sentence that matters most in the merge plan**:

> 一个绿和一个红同时存在时，只引用绿的那个是半真话。

`QUALITY_GATES.md` gate 3 reads 「CI on GitHub · 7/7 jobs green」, and that figure is about the `ci` workflow - which
does have 7 run-time jobs because the matrix expands `test` three ways. It does not cover governance. Quoting it as
evidence that the pipeline is healthy was exactly the half-truth this audit spent twenty rounds cataloguing.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ISSUES = ROOT / "KNOWN_ISSUES.md"
PLAN = ROOT / "docs" / "radar" / "MERGE_PLAN.md"


def _issues() -> str:
    return ISSUES.read_text(encoding="utf-8")


def _plan() -> str:
    return PLAN.read_text(encoding="utf-8")


def test_k37_exists_under_p0():
    text = _issues()
    index = text.index("| K-37 |")
    section = text[:index].rfind("\n## ")
    assert text[section:section + 40].strip().startswith("## P0")


def test_k37_carries_the_zero_jobs_evidence():
    row = next(l for l in _issues().splitlines() if l.strip().startswith("| K-37 |"))
    assert "jobs: 0" in row
    assert "47588515563" in row


def test_k37_says_it_is_open_until_github_is_green():
    row = next(l for l in _issues().splitlines() if l.strip().startswith("| K-37 |"))
    assert "Open until a green" in row
    assert "never been pushed" in row


def test_k37_names_the_guard_test():
    row = next(l for l in _issues().splitlines() if l.strip().startswith("| K-37 |"))
    assert "test_every_workflow_parses.py" in row


def test_the_merge_plan_has_the_section_before_deploy():
    text = _plan()
    section = text.index("合并前必须确认的一条")
    assert section < text.index("## 部署顺序")


def test_the_merge_plan_gives_three_closing_commands():
    text = _plan()
    block = text[text.index("合并前必须确认的一条"):text.index("## 部署顺序")]
    assert block.count("gh run") >= 3
    assert "8 个 job，不是 0" in block


def test_the_half_truth_sentence_is_present():
    """Gate 3 is about `ci`; quoting it as whole-pipeline health was the defect."""
    assert "只引用绿的那个是半真话" in _plan()


