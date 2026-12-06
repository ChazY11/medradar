"""Half of what we call 「已抓试验」 is not the company's own study, and the page never said so.

Round 292. Asking whether the trial query names are clickable led somewhere more important. The query name is
a bare `<code>MEDTRONIC</code>` with no link - that is the smaller half. The larger half:

**`NCT06606054` is the newest row for the `MEDTRONIC` query and its lead sponsor is 「Luciano A. Sposato」.**
Fetched from the register on 2026-12-05:

    leadSponsor    {"name": "Luciano A. Sposato", "class": "OTHER"}
    collaborators  [{"name": "W.L.Gore & Associates"}, {"name": "Medtronic"}]
    title          WSO BEAT STROKE Initiative

So the match is legitimate - Medtronic is a collaborator - and a reader clicking the sample met a stranger's
name with no way to know that. Measured across the table:

    NCT06606054  Luciano A. Sposato      (美敦力, collaborator)
    NCT07762560  Leipzig Heart Science   (波士顿科学)
    NCT07770633  The Cleveland Clinic    (史赛克)

    all 7,356 trial rows: **3,944 (54%)** have a `lead_sponsor` that does not contain the query key

**The column was in the table the whole time** - `trial.lead_sponsor`, populated correctly - and the page never
printed it. Three of the five groups with trial data show a non-group sponsor as their newest sample.

Fixed in two places: each sample row now prints its actual sponsor and, when it is not the group's own, says
「按 <KEY> 命中（合作方或器械名），不是它自己发起」; and the table's own note states the 54%, because that
number is the definition of the column - 「已抓试验」 is *trials where this name appears*, not *trials this
company runs*.

The query name still is not a link to a clinicaltrials.gov search: that page is a JS application whose HTML
carries no results, so I could not verify a URL shape from here and will not ship one I cannot check. Recorded
rather than guessed.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import groups  # noqa: E402
from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="M", note="", key="美敦力", ir_url="")


def _render(recent: list[dict]) -> str:
    html = group_page(data={
        "group": GROUP, "available": True,
        "entities": [{"name": "M", "devices": 1}],
        "queries": [{"key": "MEDTRONIC", "studies": 10, "reported": 10, "fetched": 10,
                     "complete": True, "generic": False, "recent": recent}],
        "timeline": [], "devices": 1, "studies": 10, "reported": 10, "complete_keys": 1,
        "clearances": 0, "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980},
        "pma": {"numbers": 0, "available": True, "latest": []},
    })
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_a_collaborator_match_says_whose_study_it_is():
    text = _render([{"nct": "NCT06606054", "date": "2027-03", "status": "NOT_YET_RECRUITING",
                     "sponsor": "Luciano A. Sposato"}])
    assert "Luciano A. Sposato" in text
    assert "不是它自己发起" in text


def test_the_groups_own_study_carries_no_such_note():
    text = _render([{"nct": "NCT01234567", "date": "2026-05", "status": "RECRUITING",
                     "sponsor": "Medtronic Cardiovascular"}])
    assert "不是它自己发起" not in text


def test_the_table_states_the_54_percent():
    """「已抓试验」 needs its definition where the number is, not in a footnote."""
    text = _render([{"nct": "NCT1", "date": "2026-01", "status": "", "sponsor": ""}])
    assert "3,944" in text
    assert "54%" in text
    assert "不是「它自己发起的研究」" in text


def test_the_row_carries_the_sponsor():
    source = (ROOT / "medradar" / "radar" / "groups.py").read_text(encoding="utf-8")
    assert "lead_sponsor" in source
    assert '"sponsor": str(sponsor or "")' in source


def test_the_sponsor_is_optional():
    """An older store may not fill the column; the sample must still render."""
    text = _render([{"nct": "NCT01234567", "date": "2026-05", "status": "RECRUITING"}])
    assert "NCT01234567" in text
    assert "不是它自己发起" not in text
