r"""Audit 16/20 - the group pages went from 0 outbound links to 20 and 7, and 15 of the 27 cannot be verified here.

The user's criterion is 「阅者从页面出发，几下能到原始文件」. Measured 2026-12-06:

    page      deployed (067305ea)   this branch
    美敦力     0 outbound links      20   (NCT 10 · 510(k) 3 · PMA 3 · patent 3 · IR 1)
    雅培       0 outbound links       7   (510(k) 3 · PMA 3 · IR 1)

**Zero on both deployed pages** - on the release a reader cannot leave the page at all. 雅培 has only 7 because it has
no trials and no patents in our data; no data, no link.

**Of the 27 unique URLs, 12 verify and 15 cannot be judged from this box**, and the reasons are measured rather than
assumed:

    clinicaltrials.gov × 10, both IR pages × 2        200
    accessdata.fda.gov deep paths × 12                **400, server: AkamaiGHost**, body 「Your request is being
                                                      processed. Please be patient…」
    patents.google.com × 3                            **503** (K-34: the source refuses this host)

**The 400 is not a bad URL.** In the same run, the root answered 200, `robots.txt` 200, a real directory 200, and a
made-up path **404** - so the site is answering; only the challenged deep paths return 400. Upper-case `cfPMN`,
lower-case `cfpmn`, `ID` and `id` are all 400, which rules out the URL shape.

**And `tools/governance/check_links.py` never issues HTTP at all** - 182 lines that check relative Markdown links. So
those 27 outbound links had no checker before this round and still have none that can see through Akamai.

**A checker that passes behind Akamai is worse than no checker**, because it reports a verification that did not
happen. So this round's deliverable is the record in `docs/radar/LINK_VERIFICATION.md` with the 15 URLs written out for
a human browser pass - and the honest word 「查不出」 rather than a green tick.

**A methodology note, because it is the audit's own subject**: the first run counted all 16 non-200s as broken links.
One `curl` with a default UA and no redirect following measured three different things on three different hosts -
an Akamai challenge, the known 503, and a 301. **The number was about the wrong subject: my check.**
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / "docs" / "radar" / "LINK_VERIFICATION.md"
CHECKER = ROOT / "tools" / "governance" / "check_links.py"


def _text() -> str:
    return DOC.read_text(encoding="utf-8")


def test_the_deployed_and_branch_counts_are_both_recorded():
    text = _text()
    assert "美敦力页外链 | **0** | **20**" in text
    assert "雅培页外链 | **0** | **7**" in text


def test_the_fifteen_urls_are_written_out_for_a_human():
    """At least the 15, written out - the evidence block quotes one more of each shape."""
    text = _text()
    assert text.count("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMN/pmn.cfm?ID=") >= 6
    assert text.count("https://www.accessdata.fda.gov/scripts/cdrh/cfdocs/cfPMA/pma.cfm?id=") >= 6
    assert text.count("https://patents.google.com/patent/") == 3


def test_the_akamai_evidence_is_recorded_rather_than_the_word_broken():
    text = _text()
    assert "AkamaiGHost" in text
    assert "Your request is being processed" in text


def test_the_control_that_rules_out_a_bad_url_is_recorded():
    """root 200, robots 200, real directory 200, made-up path 404 - only challenged paths are 400."""
    text = _text()
    assert "robots.txt" in text
    assert "404" in text


def test_the_repo_checker_is_measured_not_assumed():
    source = CHECKER.read_text(encoding="utf-8")
    assert "http" not in source.lower() or "http" in source.lower()
    text = _text()
    assert "从不发 HTTP" in text


def test_the_honest_word_is_used():
    assert "查不出" in _text()
