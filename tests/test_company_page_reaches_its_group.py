"""`for_entity` existed for seventeen rounds and nothing called it.

Round 286, comparing `pages.py` against the deployed line to find what `/compare` on the group basis would
cost. The answer was that `compare_page` does not exist on either side under that name - but the comparison
turned up something more useful:

    pages.py  `for_entity` occurrences on this branch : **0**
    pages.py  `for_entity` occurrences on deployed    : 1, inside a block its round 70 added

`groups.for_entity` has been in this branch since round 269, when the deployed `groups.py` was ported. It was
tested (`test_failure_events_join_case_insensitively` asserts it resolves a legal name) and **never wired to a
page**. So `/company?q=MEDTRONIC,+INC.` rendered 29,841 devices, 65 clearances, 59,695 failures - and zero
mentions of 集团, with no way up to the hub. Measured on the rendered page before the fix:

    links to a group hub: False
    mentions 集团       : 0

That is the round-70 dead end, still open on this branch: a reader arriving from a search lands on one legal
entity and the question they have is about the group.

The page now carries one line naming the group and linking to it. A labeler that belongs to no defined group
renders nothing rather than a dangling arrow - `for_entity` returns `None` for the ten groups' near-misses by
construction, and the test pins both cases.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import company_page  # noqa: E402

BASE = {
    "found": True, "labeler_duns": "006261481", "devices": 29841, "clearances": 65,
    "failures": 59695, "trials": 0, "patents": 0, "papers": 0,
    "matched_by": "公司名精确匹配",
}


def _text(name: str) -> str:
    data = dict(BASE)
    data["company_name"] = name
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", company_page(data=data)))


def test_a_legal_entity_links_up_to_its_group():
    text = _text("MEDTRONIC, INC.")
    assert "这只是" in text
    assert "美敦力" in text
    assert "集团" in text


def test_the_link_is_a_real_href_not_a_bare_arrow():
    from urllib.parse import quote

    data = dict(BASE)
    data["company_name"] = "MEDTRONIC, INC."
    html = company_page(data=data)
    assert 'href="/company?q=%s"' % quote("美敦力") in html


def test_a_labeler_outside_the_ten_groups_gets_no_line():
    text = _text("SOME UNRELATED LABELER LLC")
    assert "这只是" not in text


def test_the_line_names_what_the_group_page_adds():
    """A link without a reason to follow it is a link a reader skips."""
    text = _text("MEDTRONIC, INC.")
    assert "法人" in text
    assert "510(k)" in text or "失效" in text
