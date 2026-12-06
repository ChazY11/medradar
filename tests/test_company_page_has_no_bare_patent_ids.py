"""The audit ran on the ten group pages only, and the reader lands on the company page first.

Round 301. `first_party_audit` had been pointed at the ten group pages since round 279 and never at
`/company`. Running it there on four real pages:

    MEDTRONIC, INC.                  NCT 8/0 · PMA 8/0 · patent **0/8**
    COVIDIEN LP                      NCT 9/0 · PMA 8/0 · patent **0/8**
    BOSTON SCIENTIFIC CORPORATION    NCT 13/0 · PMA 8/0 · patent **0/8**
    ZIMMER BIOMET                    NCT 21/0 · PMA 8/0 · patent **0/1**

**Eight bare patent numbers per company page**, while the group page had linked them since round 272. The
defect sat on the page a reader reaches *before* they know a group exists.

Fixed in `patent_rows`; `pages._company_data` + `company_page` now measure **0 bare across seven real company
pages**.

**And the check had to grow, because a fixed defect nobody re-measures comes back.** `group_regression.py` now
renders ten group pages *and* each group's biggest legal entity, and runs the two judgements on the page sets
they actually apply to:

    basis_check: page vs store (group pages only)
       116 check(s), 0 disagreement(s)
    first_party_audit: identifiers without links (every rendered page)
       pages 20 · bare identifiers 0
    PASS: both judgements hold across 20 rendered pages (10 group + 10 legal entity)

**Two mistakes were made and caught in that wiring, both worth keeping.**

1. Pointing `basis_check` at company pages too produced **five "disagreements" that were not defects**:
   美敦力 failures 196,188 vs the group's 277,123 (one entity vs the group), 捷迈邦美 devices 8,148 vs
   133,737. Both numbers are right; the tool compares a page against the group's recomputation, so it only
   applies to group pages.

2. Prefixing the labels `group-美敦力=…` made the check **quietly smaller instead of failing**: `basis_check`
   looks its files up by `group.key`, missed, fell back to HTTP, and reported **38 checks instead of 116** - a
   pass that covered a third of what it claimed. The label is the bare key now.

The second is the dangerous one: a check that degrades to a smaller number when misconfigured is a check that
reports success for work it did not do.
"""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from medradar.radar.pages import company_page  # noqa: E402

BASE = {
    "found": True, "company_name": "MEDTRONIC, INC.", "labeler_duns": "006261481",
    "devices": 29841, "clearances": 65, "failures": 59695, "trials": 12,
    "patents": 40, "papers": 900, "matched_by": "公司名精确匹配",
    "brands": [], "brands_total": 0, "product_codes": [],
    "pma_count": 106,
    "patent_recent": [
        {"patent_id": "US12697326B2", "patent_date": "2026-08-04", "title": "A stent"},
        {"patent_id": "US11800000B1", "patent_date": "2025-01-02", "title": "Another"},
    ],
}


def _html(**overrides) -> str:
    data = dict(BASE)
    data.update(overrides)
    return company_page(data=data)


def test_a_patent_id_on_the_company_page_is_a_link():
    import first_party_audit

    counts = first_party_audit._counts(_html())
    assert counts.get("patent", {}).get("bare", 0) == 0, counts.get("patent")
    assert counts.get("patent", {}).get("linked", 0) >= 1, counts.get("patent")


def test_the_link_goes_to_google_patents():
    assert "patents.google.com/patent/US12697326B2" in _html()


def test_no_shape_is_bare_on_a_fully_populated_company_page():
    import first_party_audit

    html = _html(pma_recent=[{"pma_number": "P030036", "date": "2026-11-20", "trade_name": "x"}],
                 trial_recent=[{"nct_id": "NCT06606054"}])
    counts = first_party_audit._counts(html)
    assert {k: v["bare"] for k, v in counts.items() if v["bare"]} == {}


def test_the_regression_renders_company_pages_too():
    source = (ROOT / "tools" / "group_regression.py").read_text(encoding="utf-8")
    assert 'company-' in source
    assert "_company_data" in source


def test_the_regression_labels_group_pages_with_the_bare_key():
    """A prefixed label made `basis_check` miss and report 38 checks instead of 116."""
    source = (ROOT / "tools" / "group_regression.py").read_text(encoding="utf-8")
    assert "removeprefix('group-')" in source or 'removeprefix("group-")' in source
