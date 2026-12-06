r"""A 510(k) clearance shares the approval tier, because the founder's ranking list is ordered.

Round 374. The list, verbatim: 「优先呈现大型并购、关键技术授权、新型医疗器械审批、重大临床结果和重要监管变化」.

`KIND_ORDER` had `clearance` at 4 and `regulatory` at 3, so **an FDA clearance for a new device ranked below a
Medicare coverage policy change** - the list inverted for exactly the category the founder names third.

Measured 2026-12-06 on the day's bundle: the SteriLance 510(k) for a heel-incision safety lancet ranked under both
regulatory items, at importance 2 against their 3, and would have stayed there whatever the model scored it, because
kind was consulted first.

The two tables - the collector's and the renderer's - must agree, and a test asserts it, because a divergence means
the front page and the dated page order the same day differently.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for entry in (str(ROOT), str(ROOT / "tools")):
    if entry not in sys.path:
        sys.path.insert(0, entry)

import daily_collect  # noqa: E402
from medradar.radar import daily as renderer  # noqa: E402


def test_the_two_tables_agree():
    assert daily_collect.KIND_ORDER == renderer.KIND_ORDER


def test_clearance_shares_the_approval_tier():
    order = daily_collect.KIND_ORDER
    assert order["clearance"] == order["approval"], "a 510(k) is 新型医疗器械审批"


def test_clearance_outranks_regulatory():
    order = daily_collect.KIND_ORDER
    assert order["clearance"] < order["regulatory"], "the founder list puts 审批 above 监管"


def test_the_whole_list_is_in_the_founders_order():
    order = daily_collect.KIND_ORDER
    assert order["merger"] < order["approval"]
    assert order["approval"] <= order["clearance"]
    assert order["clearance"] < order["clinical"]
    assert order["clinical"] < order["regulatory"]
    assert order["regulatory"] < order["other"]


def test_a_clearance_sorts_before_a_regulatory_change_whatever_the_scores():
    """Kind is consulted first, so the model's importance cannot lift a policy note over a device approval."""
    items = [
        {"kind": "regulatory", "importance": 5, "title": "POLICY"},
        {"kind": "clearance", "importance": 1, "title": "DEVICE"},
    ]
    items.sort(key=lambda item: (daily_collect.KIND_ORDER.get(item["kind"], 9),
                                 -int(item["importance"])))
    assert [item["title"] for item in items] == ["DEVICE", "POLICY"]
