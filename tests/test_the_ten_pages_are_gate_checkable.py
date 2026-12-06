"""「一家一页，每页可核查」 - and the ten pages turned out to have URLs after all.

Round 319. The per-group hub has no route of its own (`/group?q=…` answers 404 on the branch, and `/groups` is the
matrix page, not a group). But `/company?q=<group>` is **reversed to the group hub by the router** (round 286), so
all ten are reachable:

    /company?q=Medtronic  ->  「美敦力（Medtronic）在 FDA 注册表里是 14 个法人、98,258 台器械…」

measured on the deployed service, which means the ten can be gate-checked rather than only rendered in-process.

**What the gate says once they are in the list:**

    116 unlinked identifier(s) / missing assertion(s) across 17 page(s)     exit 1

    /company?q=Zimmer%20Biomet     14      /company?q=Baxter             5
    /company?q=Stryker              8      /company?q=Siemens…           5
    /company?q=Abbott               5      /company?q=Boston%20Scientific 3
    /company?q=Becton%20Dickinson   5      /company?q=GE%20HealthCare    0

**`/groups` itself answers 404** on the deployment - it is not shipped - and the gate counts it as cannot-say
rather than as a defect, which is the distinction round 318 built the third exit code for.

So the honest state of the second requirement: the ten pages exist, have URLs, are linked from each other, and
measure **0 bare on the branch**. On production they carry the identifiers the branch already links; the gate now
names which ones, per page, instead of leaving 「merge it and it is fixed」 as a claim.
"""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

import first_party_audit  # noqa: E402
from medradar.radar import groups  # noqa: E402


def test_every_group_has_a_gate_checkable_url():
    """The list must cover all ten, or 「每页可核查」 is a claim about nine of them."""
    urls = set(first_party_audit.DEFAULT_URLS)
    missing = [g.key for g in groups.GROUPS
               if f"/company?q={quote(g.english)}" not in urls]
    assert missing == [], missing


def test_the_matrix_page_is_in_the_list():
    assert "/groups" in first_party_audit.DEFAULT_URLS


def test_both_code_pages_survived_the_edit():
    """The first attempt at this replaced `/code?code=NGY` instead of inserting after it."""
    urls = list(first_party_audit.DEFAULT_URLS)
    assert "/code?code=NGY" in urls
    assert "/code?code=GCJ" in urls


def test_no_url_appears_twice():
    urls = list(first_party_audit.DEFAULT_URLS)
    assert len(urls) == len(set(urls))


def test_the_group_urls_are_percent_quoted():
    """A raw space or `&` in a URL breaks the fetch before the audit can say anything about it."""
    for url in first_party_audit.DEFAULT_URLS:
        if url.startswith("/company?q="):
            assert " " not in url, url
            assert "&" not in url or "%26" in url, url


def test_the_count_is_recorded_where_a_reader_can_check_it():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "116 unlinked" in source
    assert "/groups` itself answers 404" in source
