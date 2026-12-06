"""The trial table's NCT column: a count is not checkable, three identifiers are.

Round 273. The group page's trial table showed 查询名 / 已抓试验 / 官方自报 / 完整度 - four numbers, none of
them a route to the register. `groups._queries` now carries `recent`, up to three `{nct, date, status}`, and
the table renders each as a link to clinicaltrials.gov.

**The status is not decoration.** Measured on the store 2026-12-05, the newest Medtronic studies by start
date are:

    NCT06606054   2027-03   NOT_YET_RECRUITING   WSO BEAT STROKE Initiative
    NCT07901049   2027-02   NOT_YET_RECRUITING   Hugo RAS Urology Post-Market Clinical Study
    NCT07772258   2027-01   NOT_YET_RECRUITING   Wearable-Supported Prehabilitation
    NCT07769424   2027-01   NOT_YET_RECRUITING   PACE Cognition Proof-of-Concept Study

Every one of the four is a plan. A bare NCT under a column headed 「已抓试验」 would present a study that has
not begun as one that has, which is the same defect as round 256's 「2027 年有 4 个」 lead - a count of a thing
that has not happened, printed in the position where a reader looks for what is happening.

Also extracted: the 完整度 cell's nested conditional became `_completeness()`. It had three states crammed
into one f-string expression - 已抓满 / 还差 N / 官方未自报 - and the third is not a failure, which the
parenthesis could not say.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.pages import group_page  # noqa: E402

GROUP = SimpleNamespace(label="美敦力", english="Medtronic", note="")
RECENT = [{"nct": "NCT06606054", "date": "2027-03", "status": "NOT_YET_RECRUITING"},
          {"nct": "NCT04121936", "date": "2019-10", "status": "COMPLETED"}]


def _payload(**query_overrides) -> dict:
    query = {"key": "MEDTRONIC", "studies": 1678, "reported": 1678, "fetched": 1678,
             "complete": True, "generic": False, "recent": RECENT}
    query.update(query_overrides)
    return {
        "group": GROUP, "available": True,
        "entities": [{"name": "MEDTRONIC, INC.", "devices": 29841}],
        "queries": [query], "timeline": [],
        "devices": 29841, "studies": 1678, "reported": 1678, "complete_keys": 1,
        "clearances": 0, "clearance_coverage": {}, "failures": {"total": 0},
        "patents": {"held": 0, "sample": 980},
    }


def test_the_table_has_a_sample_column():
    html = group_page(data=_payload())
    assert "样本试验（可点开）" in html


def test_each_sample_identifier_links_to_the_register():
    html = group_page(data=_payload())
    for row in RECENT:
        assert f'clinicaltrials.gov/study/{row["nct"]}' in html, row["nct"]


def test_a_planned_study_carries_its_status():
    """The newest studies are all NOT_YET_RECRUITING; without the status the table says "activity"."""
    html = group_page(data=_payload())
    assert "NOT_YET_RECRUITING" in html
    assert "COMPLETED" in html


def test_a_key_with_no_sample_shows_a_dash_not_an_empty_cell():
    html = group_page(data=_payload(recent=[]))
    assert "—" in html


def test_completeness_still_has_three_states():
    for extra, expected in (({"complete": True, "reported": 100, "fetched": 100}, "已抓满"),
                            ({"complete": False, "reported": 100, "fetched": 60}, "还差 40"),
                            ({"complete": False, "reported": 0, "fetched": 0}, "官方未自报")):
        html = group_page(data=_payload(**extra))
        assert expected in html, (extra, expected)


def test_the_queries_model_carries_the_sample():
    import inspect

    from medradar.radar import groups
    source = inspect.getsource(groups._queries)
    assert '"recent": recent' in source
    assert "ORDER BY start_date DESC LIMIT 3" in source
