"""Every identifier a company page shows must lead to the record it names.

Round 201, measured on the box 2026-12-05. `/company?q=medtronic` answered 200 with 19,117 bytes and
real numbers - 14 legal entities, 98,258 devices, 1,764 trials, 270 approval numbers, 178 patents - and
**zero external links**. Every `href` was site navigation. Worse, the trial table unpacked `nct_id` from
its query and then never wrote it into the row, so it listed studies a reader could not look up at all.

The footer on that page says 「每条结论都标了出处」. That was true of one helper (`_degraded_source_url`,
which covers preprints) and false of everything else.

The PMA case has a trap worth a test of its own: **a PMA number is not one record.** openFDA returns
**87** results for `pma_number:"P790017"` because the FDA keeps amending an approval under the same
number. A 510(k) number, by contrast, is unique - `k_number:"K203456"` returns 1.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import _first_party_link, _first_party_url  # noqa: E402


def test_the_four_identifier_shapes_reach_their_real_source():
    assert _first_party_url("trial", "NCT00005807") == \
        "https://clinicaltrials.gov/study/NCT00005807"
    assert _first_party_url("patent", "USD710429S1") == \
        "https://patents.google.com/patent/USD710429S1"
    assert _first_party_url("pma", "P790017") == \
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=P790017"
    assert _first_party_url("clearance", "K203456") == \
        "https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=K203456"


def test_an_unknown_shape_is_plain_text_not_a_dead_link():
    """`href="#"` looks checked and goes nowhere - worse than no link at all."""
    for kind, value in (("clearance", "not-a-number"), ("pma", ""), ("trial", "TODO"),
                        ("patent", "   ")):
        assert _first_party_url(kind, value) == "", (kind, value)
        rendered = _first_party_link(kind, value)
        assert "href=" not in rendered, rendered
        assert "target=" not in rendered, rendered


def test_the_link_carries_the_attributes_a_new_tab_needs():
    html = _first_party_link("trial", "NCT00005807")
    assert 'rel="noopener noreferrer"' in html
    assert 'target="_blank"' in html
    assert "https://clinicaltrials.gov/study/NCT00005807" in html


def test_the_company_trial_table_writes_its_nct_column():
    """The row loop ignored `nct_id` for years; a source-text check keeps it from happening again."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert '_first_party_link("trial", nct_id)' in source, (
        "the company trial table no longer links its NCT numbers")
    assert "<th>NCT</th>" in source, "the trial table lost its NCT column"


def test_the_company_patent_table_links_its_identifiers():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert '_first_party_link("patent", item.get("patent_id") or "")' in source


def test_every_url_this_helper_emits_is_https():
    """A first-hand link on an https page must not downgrade to http."""
    produced = [
        _first_party_url("trial", "NCT00005807"),
        _first_party_url("patent", "USD710429S1"),
        _first_party_url("pma", "P790017"),
        _first_party_url("clearance", "K203456"),
    ]
    for url in produced:
        assert url.startswith("https://"), url
        assert re.match(r"^https://[a-z0-9.-]+/", url), url
