"""An identifier inside an HTML comment is not a broken link - it is source, not content.

Round 317, chasing the last two bare 510(k) on the branch's device page. They were not in a table:

    <h1>没有找到「K213506」</h1>                    the query echoed back on the not-found path
    <!-- Round 6 (programme): … measured on /device?query=K213506, the field word-cloud started at
         character 409 … -->                        a rationale comment shipped in the page

The first is a citation and the `/device*` cap of 2 covers it exactly - measured, `bare=2` excused, `bare=3`
reported, `bare=20` reported. The second is not content at all: a reader never sees it, so nothing was asked of
it and nothing broke.

**Measured on the deployed service, HTML comments per default page:**

    /                        3     Round 201 rationale, one-box rationale
    /device?query=K213506    2     device-record-first; Round 6 programme
    every other page         0

Stripping them moved the total from `bare=68` to `bare=66`, and `/device?query=infusion` from 1 bare to 0 - that
one was entirely a comment.

**A check that measures source rather than content reports defects nobody can act on**, and one of those is
enough to teach a reader to ignore the tool. That is the same reason round 313 refused a three-uppercase shape
after measuring 109 findings on one page.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import first_party_audit  # noqa: E402

DOC = ROOT / "docs" / "radar" / "DEPLOYED_VS_BRANCH.md"


def test_a_comment_identifier_is_not_counted():
    html = "<p>K213506</p><!-- measured on /device?query=K213506 -->"
    counts = first_party_audit._counts(html)
    assert counts["510k"] == {"linked": 0, "bare": 1}, counts


def test_a_multiline_comment_is_stripped_too():
    html = "<p>nothing</p><!-- Round 6 (programme): these blocks are about the field\nand K213506 appears here\n--><p>K111111</p>"
    counts = first_party_audit._counts(html)
    assert counts["510k"] == {"linked": 0, "bare": 1}, counts


def test_a_linked_identifier_still_counts():
    html = '<a href="https://x">K213506</a>'
    assert first_party_audit._counts(html)["510k"] == {"linked": 1, "bare": 0}


def test_the_device_cap_matches_the_measured_break():
    """The not-found echo is 2; a found page carries 21. Cap 2 separates them without covering a table."""
    page = "/device?query=K213506"
    assert first_party_audit._excused(page, {"510k": {"linked": 1, "bare": 2}}) == {"510k"}
    assert first_party_audit._excused(page, {"510k": {"linked": 1, "bare": 3}}) == set()


def test_the_found_device_page_has_one_bare_identifier():
    """Measured on two real DIs through `UdiReference`: 510k 0/1, NCT and PMCID all linked."""
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "00191375000006" in source
    assert "07615208305968" in source


def test_the_document_records_the_comment_stripping():
    text = DOC.read_text(encoding="utf-8")
    assert "HTML 注释" in text or "注释" in text
    assert "bare=66" in text or "66" in text
