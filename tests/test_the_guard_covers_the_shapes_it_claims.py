"""The guard covered four of the six shapes the linker handles - and the two it missed are the ones on the trail.

Round 313. `_first_party_url` resolves six kinds of identifier: trial, patent, pma, clearance, product_code,
udi_di. `SHAPES` matched four: NCT, PMA, 510k, patent. So `product_code` and `udi_di` were unguarded - and
`product_code` is exactly what the round-311 matrix links through.

**Adding it as a bare three-uppercase pattern was measured and rejected:**

    /code?code=NGY            bare=7    NGY×4 · CFR · FDA · UDI
    /trials?q=medtronic       bare=5    RAS×2 · URO · FDA · UDI
    /device?query=K213506     bare=109  ISO×24 · IRU×17 · DQG×16 · ELI×6 · DZE×5 · FDA×4

A hundred-and-nine findings on one page, `ISO` alone twenty-four of them, is not a guard - it trains a reader to
ignore the tool. The refusal is recorded in the source next to the numbers that justify it.

**So the case that matters is asserted at page level**, where there are no false positives: a `/code…` page must
carry a link to `fda.gov`. It caught two immediately:

    /code?code=NGY   linked 0  bare 0  missing fda.gov
    /code?code=GCJ   linked 0  bare 0  missing fda.gov

Neither has a single identifier shape to flag - the product code is the page's own subject, printed four times,
and a shape-based guard can never see it.

**And the deployed baseline is now complete**, which it was not before:

    TOTAL  linked=1   bare=57   failures=2      across 12 default pages

Against the branch's `20 pages, bare identifiers 0`. So the 57 are a deployment gap, not a code gap - and
`docs/radar/DEPLOYED_VS_BRANCH.md` is one command each side, not a hand-copied list.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools", ROOT / "docs"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import first_party_audit  # noqa: E402

TOOL = ROOT / "tools" / "first_party_audit.py"
DOC = ROOT / "docs" / "radar" / "DEPLOYED_VS_BRANCH.md"


def test_a_product_code_page_must_reach_the_fda():
    assert first_party_audit.PAGE_ASSERTIONS
    fragment, host, reason = first_party_audit.PAGE_ASSERTIONS[0]
    assert fragment == "/code"
    assert host == "fda.gov"
    assert "classification" in reason


def test_the_assertion_only_applies_to_code_pages():
    findings = first_party_audit._page_findings
    assert len(findings("/code?code=GCJ")) == 1
    assert findings("/trials?q=medtronic") == []
    assert findings("/device?query=K213506") == []


def test_the_refusal_is_recorded_with_its_numbers():
    """A pattern rejected without the measurement would be re-proposed next quarter."""
    source = TOOL.read_text(encoding="utf-8")
    assert "ISO×24" in source
    assert "bare=109" in source
    assert "rejected" in source or "not a guard" in source


def test_the_three_uppercase_shape_was_not_added():
    """The invariant is the absence of the noisy pattern, not a fixed length.

    Round 313 pinned `== {NCT, PMA, 510k, patent}`; round 315 added PMCID and DOI, which are precise and
    belong. Pinning a set makes every legitimate addition a failure, so the assertion is the thing that
    must never appear.
    """
    names = [name for name, _pattern in first_party_audit.SHAPES]
    assert "product_code" not in names, "the noisy pattern came back"
    assert "NCT" in names and "510k" in names


def test_a_missing_assertion_counts_as_a_failure():
    source = TOOL.read_text(encoding="utf-8")
    assert "page_assertions_missing" in source
    assert "must link to" in source


def test_the_document_carries_the_deployed_totals():
    """The totals move when the shape list grows; the document has to move with them.

    Round 313 recorded `bare=57`. Round 315 added PMCID and DOI, eleven identifiers became visible, and the
    number is 68. Keeping the old assertion would have held a stale total in place.
    """
    text = DOC.read_text(encoding="utf-8")
    assert "bare=68" in text
    assert "failures=2" in text
    assert "linked=72" in text


def test_the_document_separates_deployment_from_code():
    """Round 313 wrote 「部署差，不是代码差」. Round 314 measured `/trials` and found a code gap on both sides,
    so the document no longer makes the blanket claim - it breaks the 57 down by page kind. The assertion moved
    with the finding rather than holding the earlier wording in place.
    """
    text = DOC.read_text(encoding="utf-8")
    assert "部署差" in text
    assert "代码差，第 314 轮修了" in text
    # Round 315 widened the table to six rows and narrowed the claim to the two that are pure
    # deployment: the company and device pages also carry PMC ids the linker cannot render.
    assert "只对 `/lineage` 和 `/code` 成立" in text


def test_the_document_gives_the_branch_side_too():
    text = DOC.read_text(encoding="utf-8")
    assert "group_regression.py" in text
    assert "20 页，裸标识符 0" in text


def test_the_document_carries_the_rejected_measurement():
    text = DOC.read_text(encoding="utf-8")
    assert "ISO" in text and "24" in text
    assert "训练读者忽略" in text
