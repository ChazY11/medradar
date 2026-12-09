r"""A trial's title names the study, not the company running it.

Round 540. Measured 2026-12-09 on the day's brief: **ten device trials, none of them linked to a register entity**, so
none carried an 关联档案 block. The row for

    Efficacy Verification of a Personalised SNM System

printed the study name, the NCT number, a judgement and 「还不知道的」 — and never named **INOPASE Pty Ltd**, although
the collector had it in `company` the whole time. A device R&D director's first question about a trial is who is running
it; the answer was collected and not shown.

**Two branches, and they say different things.** A sponsor that resolves to the register gets its archive reading and a
link. A sponsor that does not says so — 「这个申办方在器械注册表里没有匹配，所以没有档案读数可给」 — because a link to a
company page that answers 「没有这家公司」 is worse than the name alone.

For the day measured, all ten take the second branch: `company` is set on every one of them and `entity_duns` on none.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _row(item: dict) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._item(item, "2026-12-09", {}, set()))).strip()


def test_an_unlinked_sponsor_is_named_and_the_gap_stated():
    row = _row({"kind": "trial", "title": "Efficacy Verification of a Personalised SNM System", "summary": "S",
                "company": "INOPASE Pty Ltd", "nct_id": "NCT07980258", "published_raw": "2026-12-08",
                "sources": [{"name": "ClinicalTrials.gov", "url": "https://clinicaltrials.gov/study/NCT1"}]})
    assert "INOPASE Pty Ltd" in row
    assert "没有匹配" in row
    assert "没有档案读数可给" in row


def test_a_linked_sponsor_gets_a_link_and_its_duns():
    row = _row({"kind": "trial", "title": "T", "summary": "S", "company": "MEDTRONIC",
                "entity_duns": "006261481", "published_raw": "2026-12-08",
                "sources": [{"name": "n", "url": "https://x/1"}]})
    assert "MEDTRONIC" in row
    assert "006261481" in row
    assert "没有匹配" not in row


def test_a_trial_without_a_sponsor_says_nothing():
    row = _row({"kind": "trial", "title": "T", "summary": "S", "published_raw": "2026-12-08",
                "sources": [{"name": "n", "url": "https://x/1"}]})
    assert "申办方" not in row


def test_other_kinds_are_untouched():
    """A clearance already names its applicant in the title; a sponsor line there would be a second name."""
    row = _row({"kind": "clearance", "title": "X 获 510(k) 清关：Y", "summary": "S", "company": "X INC",
                "published_raw": "2026-12-08", "sources": [{"name": "n", "url": "https://x/1"}]})
    assert "申办方" not in row


def test_clinical_rows_get_one_too():
    """`clinical` is the news lane's word for the same thing; a reader should not learn two shapes."""
    row = _row({"kind": "clinical", "title": "T", "summary": "S", "company": "ACME",
                "published_raw": "2026-12-08", "sources": [{"name": "n", "url": "https://x/1"}]})
    assert "ACME" in row and "申办方" in row
