"""The hop the matrix sends a reader on - measured end to end, and broken on the deployed side.

Round 312, following the link round 311 added. `/groups` links every shared product code to its `/code` page;
that page is the landing point of the trail, and it had only ever been audited under `NGY`.

    /groups                      matrix cell 「GCJ」
      → /code?code=GCJ           the classification, 21 CFR 876.1500, Class 2, 24,762 devices, 189 firms
      → accessdata.fda.gov/…/cfPCD/classification.cfm?ID=GCJ

Three hops, and each was checked. **The second one is broken on the deployed side:**

    线上  /code?code=GCJ   15,116 bytes   outbound links 0   fda.gov links 0
    分支  /code?code=GCJ    3,259 bytes   outbound links 1   fda.gov links 1

So the honest answer to 「几下能到原始文件」 is: **three on the branch, two and then a stop on production.**

**One near-miss worth recording.** The branch page rendered at 3,259 bytes against the deployed 16,003, and a
5× difference reads like a stripped page. It was not: the deployed number includes the nav and the full `layout()`
wrapper, and the text of both is identical word for word. Checking before concluding saved a hunt for a
regression that did not exist - the same mistake the round-306 heading took, in the other direction.

**What the page already gets right**: it says devices are counted by registration entry and not by sales, that
product-code matching is the weakest tier, and that its numbers come from a snapshot built at 20:33 and may lag a
night. The only thing missing was the link.

`/code?code=GCJ` is in the default audit list now, because GCJ is an eight-group code and that is the case the
matrix sends a reader into - `NGY` alone never exercised it.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import first_party_audit  # noqa: E402

DOC = ROOT / "docs" / "radar" / "GROUP_PAGES.md"


def test_a_shared_code_page_is_in_the_default_audit_list():
    """`NGY` alone never exercised the page the matrix sends readers into."""
    urls = first_party_audit.DEFAULT_URLS
    assert "/code?code=GCJ" in urls, urls
    assert "/code?code=NGY" in urls


def test_the_document_carries_all_three_hops():
    text = DOC.read_text(encoding="utf-8")
    assert "/groups" in text
    assert "/code?code=GCJ" in text
    assert "classification.cfm?ID=GCJ" in text


def test_the_document_carries_the_deployed_and_branch_counts():
    text = DOC.read_text(encoding="utf-8")
    assert "15,116" in text and "3,259" in text
    assert "出站链接 0" in text and "出站链接 1" in text


def test_the_document_states_how_many_hops_each_side_needs():
    """「几下能到原始文件」 is the brief's own criterion, so the page count is the finding."""
    text = DOC.read_text(encoding="utf-8")
    assert "分支上三下" in text
    assert "线上一共两下然后停住" in text


def test_the_document_records_the_false_alarm():
    """3259 vs 16003 looked like a regression and was the layout wrapper."""
    text = DOC.read_text(encoding="utf-8")
    assert "不是回归" in text or "不是" in text
    assert "layout()" in text


def test_the_document_says_what_the_page_already_gets_right():
    """The page's own caveats are correct; only the link was missing."""
    text = DOC.read_text(encoding="utf-8")
    assert "注册条目计" in text
    assert "最弱的一档" in text
