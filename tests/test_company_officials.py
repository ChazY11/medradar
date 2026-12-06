"""The company page must show trial officials, and say why when it cannot.

Why these exist
---------------
`trial_official` is the first table that carries people, and a page that renders it wrongly is
worse than one that does not render it: an empty slot with no reason reads as "this company names
nobody", which is a claim about the world rather than a statement about our progress.

So the tests pin two things:

* a row is drawn with its NCT link, its role and the caveat that this is a *recorded role* and not
  endorsement, employment or influence - the sentence CONSTITUTION 3 requires the page to carry;
* every empty state names its own reason code, and the four reasons are distinct, because
  "not imported yet" and "the record has no officials" are different facts.

The first attempt at this file passed data without `found: True`, which sends `company_page` down
its "no such company" early return - the tests then passed while exercising none of the new code.
`found` is set explicitly here for that reason.
"""

from __future__ import annotations

import pytest

from medradar.radar.pages import company_page

OFFICIALS = [
    {"nct_id": "NCT01473134", "person": "Hillary Overholser", "role": "STUDY_DIRECTOR",
     "affiliation": "Zimmer Biomet"},
    {"nct_id": "NCT00007631", "person": "Martin A. Weinstock, MD", "role": "STUDY_CHAIR",
     "affiliation": "VA Medical Center, Providence"},
]


def _page(officials=None, gap=None) -> str:
    return company_page(data={"found": True, "company_name": "Zimmer Biomet",
                              "officials": officials or [], "official_gap": gap})


def test_the_section_is_rendered_with_the_heading():
    html = _page(OFFICIALS)
    assert "这些试验登记的研究负责人" in html


def test_every_row_links_back_to_its_trial():
    """A row that cannot be opened and checked is not evidence, it is a name in a box."""
    html = _page(OFFICIALS)
    assert '/trials?q=NCT01473134' in html
    assert '/trials?q=NCT00007631' in html


def test_the_roles_are_shown_as_words_not_enum_values():
    html = _page(OFFICIALS)
    assert "study director" in html
    assert "STUDY_DIRECTOR" not in html


def test_the_caveat_is_present():
    """CONSTITUTION 3: the page must not let a recorded role read as an endorsement."""
    html = _page(OFFICIALS)
    assert "不说明雇佣、推荐或影响力" in html


@pytest.mark.parametrize("code", [
    "officials_not_imported",
    "no_trial_to_name_officials",
    "no_official_named_for_these_trials",
    "officials_table_unreadable",
])
def test_each_empty_state_names_its_own_reason(code):
    html = _page([], gap=code)
    assert code in html, "the reason code itself must reach the reader"
    assert "没有数据，原因" in html


def test_no_officials_without_a_reason_still_says_something():
    """A missing key must degrade to a named gap, never to a silent hole."""
    html = _page([], gap=None)
    assert "officials_not_imported" in html
