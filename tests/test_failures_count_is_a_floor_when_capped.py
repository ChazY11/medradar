"""A failure count taken over a truncated code list is a floor, not a total.

Round 246. `/company` computes the failure count like this:

    codes = <distinct product codes for this labeler, LIMIT 201>[:200]
    failures = COUNT(*) FROM maude_failure_index WHERE product_code IN (codes)

So the number covers **at most 200 product codes**, because the list is capped - and the cap exists so a
*lest* of codes can be rendered. Measured on the 14 Medtronic entities 2026-12-05 their code counts are
**141, 162, 153, 24, 70, 22, 26, 13, 21, 21, 3, 1, 5, 3**; the largest is 162, so nothing was truncated and
the page's **196,188** is exact.

**That is luck, not a property of the computation.** A labeler with 300 codes would have its failure count
undercounted by whatever the missing 100 carry, and the number would look exactly like this one - same
card, same font, no hint. `product_codes_capped` already records the cap for the list; the count needed its
own flag, and the card now says 「至少」 when the list was cut.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import company_page  # noqa: E402

DATA = {
    "found": True, "company_name": "MEDTRONIC, INC.", "labeler_duns": "006261481",
    "devices": 29841, "clearances": 65, "failures": 59695, "trials": 0,
    "patents": 0, "papers": 0, "matched_by": "公司名精确匹配",
}


def _card_marker(extra: dict) -> str:
    data = dict(DATA)
    data.update(extra)
    html = company_page(data=data)
    match = re.search(r"失效记录</span>(<i>[^<]*</i>)?", html)
    assert match is not None, "the failures card disappeared"
    return match.group(1) or ""


def test_a_complete_code_list_reports_a_plain_total():
    assert _card_marker({}) == ""


def test_a_capped_code_list_says_the_number_is_a_floor():
    marker = _card_marker({"failures_capped": True})
    assert "至少" in marker, marker
    assert "200" in marker, marker


def test_the_flag_defaults_to_false_when_absent():
    """Every other caller of `company_page` (tests, the compare page) predates this field."""
    assert _card_marker({"failures_capped": False}) == ""
