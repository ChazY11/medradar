"""An excuse written for one page silently covered every page under the same prefix.

Round 302. `EXCUSED` exists for identifiers that appear inside a sentence rather than in a table cell - the
landing page naming `K213506` while explaining what can be searched. That is a real distinction and worth an
exemption.

But the exemption matched on **page prefix**, and its `/device` entry read:

    "the page cites /device?query=K213506 as an example inside an explanation - prose, not a row"

Measured against the live service 2026-12-05:

    /device?query=K213506            510k 0/**20**
    /device?query=INFUSE             510k 0/5
    /device?query=CARDINAL HEALTH    510k 0/1 · NCT 0/5
    /device?query=Medline …          510k 0/1 · NCT 0/5
    /device?query=830350380          510k 0/1 · NCT 0/1
    /device?query=X1209255           510k 0/2 · NCT 0/1

**42 bare identifiers, zero linked.** Twenty of them on one page is a table whose rows lost their links, not a
prose citation - and the excuse had been covering all of it.

Every entry now carries a **cap**, and a page above its cap is reported:

    /device?query=K213506   bare=20   excused={}          -> reported
    /device?query=INFUSE    bare=5    excused={}          -> reported
    /                      bare=1    excused=['510k']    -> excused

Verified against the live service: `/device?query=K213506` now exits **1** with `510k 0/20`, while `/` still
exits **0** with `510k 1/1`. The genuine citation is still excused; the table is not.

**And the default URL list was sampling the one shape of that page which could not show the defect**:
`/device?query=infusion` is a brand search that renders the "not found" path. `query=K213506` is in the list now.

Recorded as K-36: the branch links all of these through `_first_party_link`, so it is a deployed-vs-branch gap -
but until the branch merges, the live device page has no route to a 510(k) or a study.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(ROOT / "tools"))

import first_party_audit  # noqa: E402


def _excused(page: str, bare: int) -> set[str]:
    return first_party_audit._excused(page, {"510k": {"linked": 0, "bare": bare}})


def test_a_table_of_twenty_is_not_excused():
    assert _excused("/device?query=K213506", 20) == set()


def test_a_five_row_table_is_not_excused():
    assert _excused("/device?query=INFUSE", 5) == set()


def test_one_identifier_in_a_sentence_is_still_excused():
    assert _excused("/", 1) == {"510k"}


def test_the_cap_is_two_on_device_because_a_form_may_name_two():
    assert _excused("/device?query=x", 2) == {"510k"}
    assert _excused("/device?query=x", 3) == set()


def test_an_unrelated_page_is_never_excused():
    assert _excused("/company?q=medtronic", 1) == set()


def test_every_entry_states_a_cap():
    for key, value in first_party_audit.EXCUSED.items():
        assert isinstance(value, tuple) and len(value) == 2, key
        reason, cap = value
        assert isinstance(reason, str) and reason, key
        assert isinstance(cap, int) and 0 <= cap <= 2, key


def test_the_default_url_list_samples_a_real_device_page():
    """`query=infusion` renders the not-found path; only an identifier renders the clearance table."""
    urls = first_party_audit.DEFAULT_URLS
    assert any("K213506" in url for url in urls), urls
