"""The per-entity arithmetic, said out loud - and it names a runner-up instead of a fixed count.

Round 329. Read from the other line's `_per_entity_sentence` (their round 80), which had the idea and the caveat.
Two things about it did not move: it computed on `/compare`, where the rows carry neither `entities` nor `devices`,
so the division had no denominator there; and it hard-codes 「三家里最高的」, true only of a page comparing three.

**Here the rows do carry both**, because `groups.summary()` returns `entities_count` and `devices`. Measured on the
box 2026-12-05:

    group        entities  devices   studies   devices/entity
    美敦力              14    98258      1682            7,018
    强生                21    42430      2099            2,020
    波士顿科学            3    12862       855            4,287
    捷迈邦美             19   133737       203            7,039
    史赛克              10    64582       200            6,458
    GE 医疗             19     1774        —                93

    sentence: 按法人平摊：波士顿科学 每个法人平均 285 个试验（其次 美敦力 120）；
              捷迈邦美 每个法人平均 7,039 台器械（登记最分散，其次 美敦力 7,018）。

**That is the comparison the page exists to make**: 波士顿科学 registers 12,862 devices through three legal
entities and 855 studies through them, while 捷迈邦美 spreads 133,737 devices over nineteen. Same table, opposite
structure - and neither is 「better」, which the sentence says.

**`entities_count` was checked against `len(_entities(...))` for all ten and agrees**, so the denominator is the
list the page prints. (The 23 / 20 / 25 figures from round 284 are **DUNS**, not entities - one legal entity can
hold several registration sites, so the two are different denominators and not a disagreement.)
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar.groups_chart import per_entity_sentence  # noqa: E402

PAGES = ROOT / "medradar" / "radar" / "pages.py"

ROWS = [
    {"label": "波士顿科学", "entities": 3, "devices": 12862, "studies": 855},
    {"label": "美敦力", "entities": 14, "devices": 98258, "studies": 1682},
    {"label": "捷迈邦美", "entities": 19, "devices": 133737, "studies": 203},
]


def test_it_names_both_extremes():
    html = per_entity_sentence(ROWS)
    assert "波士顿科学" in html      # 855 / 3 = 285 studies per entity, the highest
    assert "捷迈邦美" in html        # 133,737 / 19 = 7,039 devices per entity, the highest
    assert "285" in html and "7,039" in html


def test_it_names_a_runner_up_instead_of_a_fixed_count():
    """「三家里最高的」 goes stale the moment a fourth group exists."""
    html = per_entity_sentence(ROWS)
    assert "其次" in html
    assert "三家" not in html


def test_it_refuses_to_rank():
    html = per_entity_sentence(ROWS)
    assert "不是优劣" in html
    assert "登记结构" in html


def test_one_usable_row_is_not_a_comparison():
    assert per_entity_sentence(ROWS[:1]) == ""


def test_a_zero_entity_count_does_not_divide():
    bad = [{"label": "x", "entities": 0, "devices": 5, "studies": 1},
           {"label": "y", "entities": 0, "devices": 9, "studies": 2}]
    assert per_entity_sentence(bad) == ""


def test_an_unharvested_study_count_is_skipped_not_counted_as_zero():
    """Five groups have never had a query harvested; `None` must not be divided as 0."""
    rows = [{"label": "a", "entities": 2, "devices": 10, "studies": None},
            {"label": "b", "entities": 2, "devices": 20, "studies": None}]
    assert per_entity_sentence(rows) == "" or "试验" not in per_entity_sentence(rows)


def test_the_route_passes_the_denominator():
    source = PAGES.read_text(encoding="utf-8")
    section = source[source.index("def groups_chart_view"):]
    section = section[:section.index('"entities": data.get("entities_count")') + 200]
    assert '"entities": data.get("entities_count")' in section


def test_the_sentence_is_on_the_page():
    source = (ROOT / "medradar" / "radar" / "groups_chart.py").read_text(encoding="utf-8")
    assert "per_entity_sentence(rows)" in source
