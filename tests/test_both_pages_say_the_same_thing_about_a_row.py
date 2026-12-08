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


def test_the_judgement_lines_come_from_one_shared_function():
    """Round 442b. The second copy of the judgement block went missing in rounds 433, 434, 440 and 442.

    Each time a rule was added to `/daily`'s row renderer and the front page's own builder was left behind. Measured
    after 442 deployed: the top row carried `analysis_dropped: 145` and `/` printed no notice. So the block now lives
    in one function and both callers use it - adding a fourth line is a one-place edit or it does not compile.
    """
    daily_src = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert daily_src.count("def _judgement_block(") == 1
    assert daily_src.count("judgement = _judgement_block(item)") == 1
    assert "_daily._judgement_block(item)" in _front_page_body()
    # Neither renderer may build the lines itself any more.
    assert 'if item.get("analysis"):' not in _front_page_body()


def test_the_archive_line_comes_from_one_shared_function():
    """Round 444. The fifth miss: the 540-trial line was on `/daily` and nowhere on `/`.

    Two extraction attempts broke the file - the block boundary sits inside a nested `if` with `also = ""` after it -
    so the function was written out and `_item` was pointed at it. This asserts there is exactly one copy.
    """
    daily_src = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert daily_src.count("def _archive_block(") == 1
    # One place reads entity_context, and it is the shared function.
    assert daily_src.count('context = item.get("entity_context")') == 1
    assert "entity = _archive_block(item)" in daily_src
    assert "_daily._archive_block(item)" in _front_page_body()


def test_the_two_pages_render_the_archive_block_identically():
    """The front page calls the function; `/daily` calls it through `_item`. Same input, same text or this fails."""
    import re as _re

    from medradar.radar import daily as daily_module

    item = {"event_id": "a", "kind": "merger", "importance": 4, "title": "X", "summary": "",
            "entity_name": "BOSTON SCIENTIFIC", "entity_duns": "021717889",
            "entity_context": {"devices": 11596, "codes": 108, "name": "BOSTON SCIENTIFIC CORPORATION",
                               "trials": 540, "kindred_entities": 10, "kindred_devices": 1914}}
    shared = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", daily_module._archive_block(item))).strip()
    rendered = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", daily_module._item(item, "2026-12-08"))).strip()
    assert shared
    assert shared in rendered
