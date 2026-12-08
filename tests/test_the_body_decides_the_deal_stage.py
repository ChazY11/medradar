r"""When the body says 「has agreed to buy」, the status is not 「源里没说明」.

Round 487. Measured 2026-12-08 on `/daily/2026-12-08`, reading the page as the founder's reader would:

    并购与交易  Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy
    分析判断：剥离以推进145亿美元收购Penumbra，且交易附前置条件
    交割状态：源里没说明

The collector had already fetched that article's body (round 481), and it says

    「Merit Medical Systems said Monday that it **has agreed to buy** Boston Scientific's peripheral embolization
     coils for $750 million in cash」

which is 已签约未交割 in the article's own words. `_deal_stage` was reading only `title` + `summary`, and the summary
is a Chinese translation of the title — so the one field founder rule 4 exists for was blank on the row where the day's
most important deal sits.

`source_figures` is now part of what it reads. The rule is unchanged and still conservative: a title, a summary and a
body with none of the three sets of markers still gets 「源里没说明」, because an unknown status printed as a known one
is the error the rule forbids.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402

MEASURED = {
    "kind": "merger",
    "title": "Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy",
    "summary": "波科为收购Penumbra剥离外周栓塞弹簧圈业务",
    "source_figures": ("Merit Medical Systems said Monday that it has agreed to buy Boston Scientific's peripheral "
                       "embolization coils for $750 million in cash."),
}


def test_the_measured_row_is_signed_not_unknown():
    assert daily._deal_stage(MEASURED) == "已签约未交割"


def test_without_the_body_it_stays_unknown():
    """The old behaviour, kept: the title alone does not say, so neither do we."""
    item = dict(MEASURED)
    item["source_figures"] = ""
    assert daily._deal_stage(item) == "源里没说明"


def test_a_completed_deal_in_the_body_is_closed():
    item = dict(MEASURED)
    item["source_figures"] = "The company completed the sale on Monday."
    assert daily._deal_stage(item) == "已交割"


def test_talks_in_the_body_are_only_announced():
    item = dict(MEASURED)
    item["source_figures"] = "The two companies are in talks about combining."
    assert daily._deal_stage(item) == "仅公告"


def test_a_body_with_no_marker_changes_nothing():
    item = dict(MEASURED)
    item["source_figures"] = "The device treats peripheral arterial disease."
    assert daily._deal_stage(item) == "源里没说明"


def test_a_clearance_row_still_carries_no_stage():
    """An approval has no 交割; the line must not appear on those rows."""
    assert daily._deal_stage({"kind": "clearance", "title": "X 获 510(k) 清关", "summary": ""}) == ""
