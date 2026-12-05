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

from medradar.radar.pages import (  # noqa: E402
    _first_party_link,
    _first_party_url,
    _paper_link,
)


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


def test_a_paper_id_resolves_through_the_helper_that_already_existed():
    """Round 211: `_degraded_source_url` knew PMC ids and DOIs; the company paper table never asked."""
    assert "pmc.ncbi.nlm.nih.gov/articles/PMC1234567" in _paper_link("PMC1234567")
    assert "doi.org/10.1038/s41586-020-1234-5" in _paper_link("10.1038/s41586-020-1234-5")
    assert "doi.org/10.64898/2026.11.05.764175" in \
        _paper_link("biorxiv_10.64898_2026.11.05.764175")


def test_an_unknown_paper_key_stays_text():
    assert _paper_link("some-cache-key") == "some-cache-key"
    assert _paper_link("") == ""


def test_the_company_pma_table_links_its_numbers():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert '_first_party_link("pma", item.get("pma_number") or "")' in source, (
        "the company PMA table stopped linking its approval numbers")


def test_the_company_paper_table_links_its_identifiers():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert '_paper_link(item.get("paper_id") or "")' in source


def test_no_trial_table_renders_a_bare_nct_number():
    """Round 212: `/trials?q=medtronic` held 16 NCT numbers and zero links.

    Every `nct_id` a table writes is either a first-party link or the site-internal `/trials?q=`
    anchor - there is no third form that is allowed to end up as plain text.
    """
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    bare = [line.strip() for line in source.splitlines()
            if '<td>{esc(item.get("nct_id") or "")}</td>' in line]
    assert bare == [], bare


def test_at_least_three_trial_tables_link_their_numbers():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert source.count('_first_party_link("trial"') >= 3, (
        "fewer trial tables link than did in round 212")
