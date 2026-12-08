r"""The front page and the brief must say the same things about the same row.

Round 441. Round 440 added 「这家企业在前 N 份简报里也出现过」 to `/daily` and not to `/`. Round 434 did exactly the
same thing with the company cluster, and round 433 with the important count: **one rule, two renderers, and the second
copy quietly missing.**

Measured 2026-12-08 after round 440 deployed:

    /daily   「这家企业在前」  3 occurrences
    /        「这家企业在前」  0 occurrences
    /        「交割状态」      0 occurrences

The front page carries its own row builder (`rows` inside `_landing_daily`), separate from `daily._item`. That is not
wrong in itself - the front page shows a shorter row - but every editorial rule now has to be written twice, and this
test is the assertion that catches the second copy going missing.

It checks the **shared helpers**, not the exact markup: whatever the front page prints, it must ask the same functions
`/daily` asks.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _pages() -> str:
    return (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")


def _front_page_body() -> str:
    """The `_landing_daily` function only - not the whole 12,000-line module."""
    source = _pages()
    start = source.index("def _landing_daily(")
    end = source.index("\ndef ", start + 10)
    return source[start:end]


def test_the_front_page_asks_for_the_deal_stage():
    """Founder rule 4 applies to every row a reader sees, and `/` is where most of them are read."""
    assert "_daily._deal_stage(" in _front_page_body()


def test_the_front_page_asks_for_the_recent_history():
    """Founder deliverable 「持续追踪一项重大企业事件」 is worth nothing if only the second page has it."""
    assert "_daily._recent_line(" in _front_page_body()


def test_the_front_page_computes_the_history_once_not_per_row():
    """Round 440's other lesson: the reader is per-row, the history is per-page."""
    body = _front_page_body()
    assert "_daily._recent_history(" in body
    # Exactly one call: inside the row loop it would run once per row.
    assert body.count("_daily._recent_history(") == 1


def test_the_brief_and_the_front_page_share_the_functions():
    """Both call the same two helpers, so a rule change lands in one place."""
    daily_src = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert daily_src.count("def _deal_stage(") == 1
    assert daily_src.count("def _recent_line(") == 1
    assert daily_src.count("def _recent_history(") == 1
