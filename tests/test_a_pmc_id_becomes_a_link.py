"""A seventh shape, one owner for it, and the third table whose own column skipped the helper.

Round 316. Round 315 added PMCID and DOI to the audit and found eleven identifiers it had been blind to. This
makes the linker able to render them:

    pmcid -> https://pmc.ncbi.nlm.nih.gov/articles/PMC10356446/
    doi   -> https://doi.org/10.1155/2021/2192913

**Both URLs were probed, and neither could be read from this host** - PM-C answers 200 with a reCAPTCHA
interstitial, `doi.org` resolves to the publisher which then answers 403. That is the position
`patents.google.com` (503) and `accessdata.fda.gov` (anti-bot countdown) are already in: **the right page for a
person, unprobeable for a bot.** NCBI's `/pmc/articles/PMC…` form redirects to the host used here, so the
canonical one is used directly.

**`_degraded_source_url` already resolved PMC ids - since round 191.** Two definitions of one thing drift (round
262), and they had: measured, the old one had no length bound and built a URL for `PMC1`, while the new one
required 6-9 digits to match the audit's `PMC\\d{6,9}`. The old one now delegates, so the bound lives in one place.

**And the fifth bare-identifier table.** `/company?q=abbott` printed five PMC ids as text - PMC13448854,
PMC13182386, PMC13687593, PMC13788349, PMC13655711 - in the 年份 / 编号 / 标题 table, while `_paper_link` had
resolved both PMC ids and DOIs since round 211 and the device page had used it since. Third instance of exactly
this shape: patents on the company page (301), NCT on the trials page (314), PMC ids on the company page (316).

Measured after:

    abbott      linked=13  bare=0    PMA 8 · PMCID 5
    Medtronic   linked=16  bare=0    PMA 8 · NCT 6 · PMCID 2
    Stryker     linked=22  bare=0    PMA 8 · NCT 14
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from medradar.radar.pages import _degraded_source_url, _first_party_url  # noqa: E402

PAGES = ROOT / "medradar" / "radar" / "pages.py"


def test_a_pmc_id_becomes_a_link():
    assert _first_party_url("pmcid", "PMC10356446") == (
        "https://pmc.ncbi.nlm.nih.gov/articles/PMC10356446/")


def test_the_linker_bound_matches_the_audit_bound():
    """A linker looser than its own guard builds URLs for ids that do not exist."""
    assert _first_party_url("pmcid", "PMC123456")
    assert not _first_party_url("pmcid", "PMC12345")
    assert not _first_party_url("pmcid", "PMC1")


def test_a_doi_becomes_a_resolver_link():
    assert _first_party_url("doi", "10.1155/2021/2192913") == "https://doi.org/10.1155/2021/2192913"


def test_the_old_resolver_delegates_instead_of_repeating_the_bound():
    """Two definitions of one shape drift - and these two had: `PMC1` linked from one and not the other."""
    assert _degraded_source_url("PMC10356446") == _first_party_url("pmcid", "PMC10356446")
    assert _degraded_source_url("PMC1") == "", "the unbounded copy is back"


def test_the_old_resolver_still_handles_server_prefixed_dois():
    assert _degraded_source_url("biorxiv_10.64898_2026.11.05.764175") == (
        "https://doi.org/10.64898/2026.11.05.764175")


def test_an_unknown_shape_stays_plain_text():
    assert _degraded_source_url("not-an-id") == ""


def test_every_paper_id_column_goes_through_the_helper():
    """The invariant is not 「this line, in this function」 - it is 「no plain-text paper id anywhere」.

    The first version of this test looked up the *first* `_paper_link(...)` and asserted its enclosing function
    was `company_page`; it found the device page's call instead, which has been correct since round 211. Counting
    the pages that get it right is not the claim - no page getting it wrong is.
    """
    source = PAGES.read_text(encoding="utf-8")
    assert "def company_page" in source
    plain = [line for line in source.splitlines()
             if "paper_id" in line and "_paper_link" not in line
             and "esc(item" in line or 'paper_id") or ""' in line and "_paper_link" not in line]
    # every remaining mention is either a dict key, a query, or the helper call itself
    offenders = [line.strip() for line in plain if "<td>" in line]
    assert offenders == [], offenders


def test_the_company_paper_column_is_not_plain_text_again():
    source = PAGES.read_text(encoding="utf-8")
    assert '<td>{esc(item.get("paper_id") or "")}</td>' not in source
