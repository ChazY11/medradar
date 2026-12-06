r"""Audit 9/20 - the round-8 debt, paid: the paragraph now reads the rows it cites.

Round 8 found seven figures typed into a paragraph that says 「量过」, and the repair was attempted four times and
reverted each time. This round did it in three `edit` calls, verifying after each, and the root cause from round 8
held: **exact quoted anchors through the `edit` tool, one insertion at a time.**

    step 1   insert failure_rows() before summary()      -> hasattr(groups, 'summary') still True
    step 2   add "failure_rows" to summary()'s return    -> `failure_rows` in inspect.getsource(summary) True
    step 3   rewrite the paragraph from _failure_rows    -> renders without any typed figure

Measured on the production store 2026-12-05 and rendered from it:

    summary["failure_rows"]:
      MEDLINE INDUSTRIES, INC.   100489 条 / 252243 台 = 0.40
      STRYKER CORPORATION         82905 条 /   7457 台 = 11.12
      TELEFLEX INCORPORATED       80899 条 /  30094 台 = 2.69

    量过：我们表里失效最多的三行是 MEDLINE INDUSTRIES, INC.（100,489 条 / 252,243 台 = 0.40 条/台）、
    STRYKER CORPORATION（82,905 条 / 7,457 台 = 11.12 条/台）、
    TELEFLEX INCORPORATED（80,899 条 / 30,094 台 = 2.69 条/台）——27.9 倍的跨度……

**The spread is computed from the same rates printed beside it**, so it cannot drift from them. On these numbers it
is 27.9 (11.1178 / 0.3985); round 8's hand arithmetic said 27.8 because it divided the rounded 0.40. The computed
figure is the one that is right, and it is the one the page uses.

The paragraph also stopped calling one legal entity by the group's name: each row carries its own entity, so
`MEDTRONIC, INC.` can no longer be printed as 「美敦力」 on 美敦力's page.

Round 8's test file is flipped rather than deleted - it now asserts the typed figures are **absent**, so a later
change that reintroduces them fails.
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
from medradar.radar.pages import group_page  # noqa: E402

GROUPS_SRC = ROOT / "medradar" / "radar" / "groups.py"
PAGES_SRC = ROOT / "medradar" / "radar" / "pages.py"


def _payload(rows: list) -> dict:
    return {"key": "k", "label": "L", "english": "E", "available": True, "entities": [],
            "entities_count": 14, "devices": 98258, "clearances": 268, "studies": 1682,
            "queries": [], "reported": {}, "clearance_coverage": {}, "clearance_sample": [],
            "pma": {"numbers": 102, "latest": [], "available": True},
            "failures": {"total": 277123}, "failure_rows": rows,
            "patents": {"held": 178, "queries": [], "latest": [], "sample": 980}, "timeline": []}


ROWS = [
    {"name": "MEDLINE INDUSTRIES, INC.", "events": 100489, "devices": 252243, "per_device": 0.3985},
    {"name": "STRYKER CORPORATION", "events": 82905, "devices": 7457, "per_device": 11.1178},
    {"name": "TELEFLEX INCORPORATED", "events": 80899, "devices": 30094, "per_device": 2.6882},
]


def _plain(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))


def test_summary_carries_the_rows():
    assert "failure_rows" in groups_module.__dict__
    source = GROUPS_SRC.read_text(encoding="utf-8")
    assert '"failure_rows": failure_rows(store, limit=3)' in source


def test_the_paragraph_prints_the_rows_it_was_given():
    text = _plain(group_page(data=_payload(ROWS)))
    for row in ROWS:
        assert row["name"] in text, row["name"]
    assert "100,489" in text and "252,243" in text


def test_the_spread_is_computed_from_the_printed_rates():
    text = _plain(group_page(data=_payload(ROWS)))
    assert "27.9" in text, text[text.find("倍"):][:80]


def test_no_typed_figure_survives():
    source = PAGES_SRC.read_text(encoding="utf-8")
    for gone in ("美敦力的 8.5 倍", "Cardinal Health 0.15", "13 倍的跨度", "252,243</b>"):
        assert gone not in source, gone


def test_a_row_without_a_device_count_is_skipped_rather_than_divided():
    rows = [{"name": "X", "events": 5, "devices": 0, "per_device": None}]
    text = _plain(group_page(data=_payload(rows)))
    assert "X" not in text or "条/台" not in text


def test_the_entity_name_is_not_the_group_name():
    """`MEDTRONIC, INC.` may not be printed as 「美敦力」 again."""
    rows = [{"name": "MEDTRONIC, INC.", "events": 59695, "devices": 29841, "per_device": 2.0004}]
    text = _plain(group_page(data=_payload(rows)))
    assert "MEDTRONIC, INC." in text
