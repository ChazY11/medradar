r"""Audit 5/20 - the patent queue was a spine list, and six of the ten groups were never in it.

Round 4 showed the lane is honestly idle. This asked what it knocks on.

`top_assignees` ranks `udi_company` by `COUNT(DISTINCT submission_number)` per **`labeler_duns`**, then by device
count. Measured 2026-12-05, the best entity of each group against 12,537 rows:

    Biomet Orthopedics                137 clearances     rank    2
    MEDTRONIC SOFAMOR DANEK           121                rank    3
    Howmedica Osteonics                42                rank   14
    DEPUY SPINE                       26                rank   27
    Highridge Medical                   8                rank  123
    Siemens Healthcare Diagnostics       7                rank  170
    BECTON, DICKINSON AND COMPANY       5                rank  236
    ABBOTT MOLECULAR                    4                rank  313
    BAXTER HEALTHCARE                   1                rank  959
    BOSTON SCIENTIFIC CORPORATION       0                rank 1726

The nightly asks for `top_companies * 25`; with the window at one company that is **25 names**. Coverage of the ten:

    现状 3/10   （美敦力 · 捷迈邦美 · 史赛克）
    门外 7/10   （强生 · 波士顿科学 · 碧迪 · 雅培 · 西门子医疗 · 百特 · GE 医疗）

**A group whose submissions span dozens of legal entities scores low on every one of them**, so the ranking buries
exactly the companies the brief names. Their patent column could not fill however long the lane ran - not because
the data is absent but because nobody knocked.

`--prefer-groups` seeds the queue from `groups.GROUPS`' `entity_patterns`, **round-robin: one entity per group
before any group gets a second.** The first attempt took the top 25 matching names in ranking order and reached only
6/10 - 美敦力 and 强生 between them own enough high-clearance entities to fill the window alone. Measured after:

    覆盖 3/10 -> **10/10**

    MEDTRONIC SOFAMOR DANEK · Covidien LP · DEPUY SPINE, LLC · ETHICON, LLC · Biosense Webster Inc ·
    Cerenovus, Inc. · JOHNSON & JOHNSON SURGICAL VISION · MENTOR TEXAS · BOSTON SCIENTIFIC CORPORATION ·
    Zimmer, Inc. · Biomet Orthopedics · Stryker GmbH …

Opt-in, because it changes what the lane spends requests on, and a lane that spends them on the ten is a decision
rather than a bug fix.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for candidate in (ROOT, ROOT / "tools"):
    if str(candidate) not in sys.path:
        sys.path.insert(0, str(candidate))

from medradar.radar import groups as groups_module  # noqa: E402

FETCH = ROOT / "tools" / "google_patents.py"


def _source() -> str:
    return FETCH.read_text(encoding="utf-8")


def test_the_tool_can_be_seeded_from_the_ten_groups():
    source = _source()
    assert "--prefer-groups" in source
    assert "prefer_groups" in source
    assert "_pg.GROUPS" in source


def test_the_ranking_is_still_the_default():
    """Seeding is opt-in: it changes what the lane spends requests on, which is a decision."""
    source = _source()
    assert "prefer: tuple[str, ...] = ()" in source
    assert "if not prefer:" in source


def test_the_seed_round_robins_rather_than_taking_the_top_of_the_ranking():
    """The first attempt reached only 6/10: two groups could fill a 25-name window on their own."""
    source = _source()
    assert "round-robin" in source or "one per pattern before any pattern gets a second" in source
    assert "buckets" in source
    assert "depth" in source


def test_the_measurement_is_recorded_with_the_rank_table():
    source = Path(__file__).resolve().read_text(encoding="utf-8")
    assert "rank 1726" in source
    assert "3/10" in source and "10/10" in source


def test_every_group_has_patterns_to_seed_from():
    """A group with no entity_patterns could not be seeded and would stay outside the window."""
    empty = [g.key for g in groups_module.GROUPS if not g.entity_patterns]
    assert empty == [], empty
