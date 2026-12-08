r"""已完成交割 / 已签约未交割 / 仅公告 are three facts, and the brief must not merge them.

Round 439. Founder rule 4: 每条事实带状态：已完成交割 / 已签约未交割 / 仅公告——三者不得混为一谈.

Measured 2026-12-08: **no item in the brief carried a status of any kind** - the field did not exist - and that day's
most important row was

    Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy

A reader could not tell whether that deal had closed, was signed but not closed, or had merely been announced. That is
the one distinction the rule exists for, missing on the one row where it matters most.

`_deal_stage` reads **only the words the source used**, and its ordering was corrected by measurement:
「Acme in talks to buy Beta」 matched 「to buy」 and was labelled 已签约未交割 while nothing had been signed. The
precedence is **已交割 → 仅公告 → 已签约未交割**: a completed deal may quote the agreement it closed, and talks may
quote the deal they are discussing, but neither may read as further along than the words support.

A title with none of the markers gets 「源里没说明」, not the likeliest reading. An unknown status printed as a known
one is exactly what the rule forbids.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(title: str, kind: str = "merger"):
    return {"title": title, "summary": "", "kind": kind}


def test_a_closed_deal_is_closed():
    assert daily._deal_stage(_item("Medtronic completes acquisition of X")) == "已交割"
    assert daily._deal_stage(_item("Medtronic closes its purchase of X")) == "已交割"


def test_a_signed_deal_is_not_reported_as_closed():
    assert daily._deal_stage(_item("Stryker agrees to acquire Inari")) == "已签约未交割"
    assert daily._deal_stage(_item("某公司拟收购另一家")) == "已签约未交割"


def test_talks_are_not_a_signature():
    """The measured bug: 「in talks to buy」 contains 「to buy」 and was labelled 已签约未交割."""
    assert daily._deal_stage(_item("Acme in talks to buy Beta")) == "仅公告"
    assert daily._deal_stage(_item("某公司正在洽谈收购")) == "仅公告"


def test_completion_beats_the_agreement_it_quotes():
    """A completed deal routinely names the agreement it closed; that must not demote it to 已签约未交割."""
    assert daily._deal_stage(_item("X completes sale after agreeing to divest Y")) == "已交割"


def test_the_measured_row_says_the_source_did_not_say():
    """Boston Scientific's actual title names no stage. Guessing 「已签约」 would be the rule's exact error."""
    assert daily._deal_stage(
        _item("Boston Scientific offloads peripheral embolization coils ahead of Penumbra buy")) == "源里没说明"


def test_a_clearance_has_no_deal_stage():
    assert daily._deal_stage(_item("Some 510(k) clearance", kind="clearance")) == ""
    assert daily._deal_stage(_item("Boston Scientific wins FDA approval", kind="approval")) == ""


def test_the_page_prints_it_and_only_where_it_means_something():
    rendered = daily._item({"event_id": "abc123", "kind": "merger", "importance": 4,
                            "title": "Medtronic completes acquisition of X", "summary": ""}, "2026-12-08")
    assert "交割状态" in rendered
    assert "已交割" in rendered
    routine = daily._item({"event_id": "abc124", "kind": "clearance", "importance": 2,
                           "title": "Some 510(k) clearance", "summary": ""}, "2026-12-08")
    assert "交割状态" not in routine
