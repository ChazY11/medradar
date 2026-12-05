"""「分支上是 0」 was only true for the twenty pages the regression renders.

Round 314, correcting round 313. `group_regression.py` renders ten group pages and ten company pages; `/lineage`
and `/trials` were never among them, so the claim that production's 57 bare identifiers were "a deployment gap,
not a code gap" had not been checked for those two pages.

Measured on the branch, by calling the page functions directly:

    /lineage            510k 15 linked / 1 bare    the 1 is `placeholder="K213440"` in the search box
    /trials?q=medtronic NCT   0 linked / 50 bare   <- same defect as production

**So `/trials` was a code gap on both sides.** `trials_page` printed the NCT id as text:

    f'<td class="small muted">{esc(str(nct or ""))}</td></tr>'

while the same page already used `_first_party_link` elsewhere. A list page whose own identifier column does not
use the helper - the third instance of this exact shape, after the company page's patent ids (round 301) and the
device page's clearances (round 302).

After the fix, measured the same way:

    /lineage            excused=['510k']  unlinked 0   510k 15/1
    /trials?q=medtronic excused={}        unlinked 0   NCT 50/0

**And the general lesson is about the boundary of a check, not about this page.** A regression that renders twenty
pages says nothing about the other twenty, and 「0」 from it is a statement about its own list. Round 306 said the
same thing about `first_party_audit` never having looked at `/company`; this is the same sentence one page further
on.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "medradar" / "radar" / "pages.py"
DOC = ROOT / "docs" / "radar" / "DEPLOYED_VS_BRANCH.md"


def test_the_trials_table_links_its_nct_column():
    """The page lists trials; its identifier column has to be the way to the register."""
    source = PAGES.read_text(encoding="utf-8")
    assert '_first_party_link("trial", nct)' in source
    assert 'esc(str(nct or ""))' not in source, "the plain-text render came back"


def test_the_trials_row_is_inside_trials_page():
    """The nearest top-level `def` above the fixed line is `trials_page`.

    (Slicing to the next `def ` lands on an inner helper - `phase_label` is defined inside the function - so the
    check walks upwards instead.)
    """
    lines = PAGES.read_text(encoding="utf-8").splitlines()
    target = next(i for i, line in enumerate(lines) if '_first_party_link("trial", nct)' in line)
    enclosing = next(line for line in reversed(lines[:target + 1]) if line.startswith("def "))
    assert enclosing.startswith("def trials_page"), enclosing


def test_the_document_corrects_the_earlier_claim():
    """A wrong sentence from the previous round stays in the record with its correction."""
    text = DOC.read_text(encoding="utf-8")
    assert "没验过" in text or "从来没在那个回归里渲染过" in text
    assert "不是部署差" in text


def test_the_document_gives_both_sides_for_both_pages():
    text = DOC.read_text(encoding="utf-8")
    assert "NCT   0/50" in text
    assert "NCT  50/0" in text
    assert "placeholder" in text


def test_the_document_separates_the_five_page_kinds():
    """「Merge and it is fixed」 is true for four of them and false for /trials."""
    text = DOC.read_text(encoding="utf-8")
    assert "代码差，第 314 轮修了" in text
    assert "「合并一下就好了」只对 `/lineage` 和 `/code` 成立" in text


def test_the_lesson_is_recorded_as_a_boundary_not_a_bug():
    """A regression over twenty pages says nothing about the other twenty."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "says nothing about the other twenty" in source
