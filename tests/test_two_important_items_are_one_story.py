r"""Two important items from one company are one story, not two rows.

Round 434. Measured 2026-12-08: **Boston Scientific held two of the brief's six 4/5 items** -

    merger    4/5  Boston Scientific offloads peripheral embolization coils ahead of the Penumbra buy
    approval  4/5  Boston Scientific wins FDA approval for IVL catheter to challenge J&J

In a list of 35 rows they sit at positions 1 and 15 and read as two unrelated facts. Together they are one company
funding an acquisition by divesting, while opening a second front against J&J - which is what a reader tracks.

**The score threshold is what keeps the rule honest, and it was found by measurement.** A naive 「same name appears
twice」 grouped `Greenwave Technology Solutions` and `Iveda Solutions` under `SOLUTIONS` on the same day: two unrelated
companies, one fabricated story. Requiring **both** items to reach `_IMPORTANT_AT` keeps Boston Scientific (2 × 4/5)
and drops Blue Belt (2 × 2-3/5 routine clearances), which is the line between a story and volume.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _item(name: str, kind: str = "clearance", importance: int | None = 2,
          repeat: str | None = None, summary: str = ""):
    return {"entity_name": name, "kind": kind, "importance": importance,
            "repeat_of": repeat, "summary": summary or kind, "title": "t"}


def _text(items) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._company_cluster_note(items))).strip()


def test_two_important_items_from_one_company_are_named_together():
    out = _text([
        _item("BOSTON SCIENTIFIC", "merger", 4, summary="为收购Penumbra出售外周栓塞"),
        _item("BOSTON SCIENTIFIC", "approval", 4, summary="IVL 导管获批挑战强生"),
    ])
    assert "Boston Scientific" in out
    assert "2" in out
    assert "一次布局" in out


def test_a_shared_word_is_not_a_shared_company():
    """The measured false positive: Greenwave Technology Solutions and Iveda Solutions."""
    out = _text([_item("SOLUTIONS", "other", 1), _item("SOLUTIONS", "other", 1)])
    assert out == ""


def test_two_routine_clearances_are_volume_not_a_story():
    out = _text([_item("BLUE BELT", "clearance", 3), _item("BLUE BELT", "clearance", 2)])
    assert out == ""


def test_a_cluster_already_reported_is_not_repeated():
    out = _text([
        _item("X CORP", "merger", 4, repeat="2026-12-01"),
        _item("X CORP", "approval", 4, repeat="2026-12-02"),
    ])
    assert out == ""


def test_a_half_new_cluster_says_which_half():
    """Round 434b. Measured 2026-12-08: the Boston Scientific approval was a repeat and the merger was not.

    The front page passed non-repeats and `/daily` passed all items, so the same cluster read 「2 条」 on one page and
    vanished on the other. One rule now, and the reader is told which half they have already seen.
    """
    out = _text([
        _item("X CORP", "merger", 4),
        _item("X CORP", "approval", 4, repeat="2026-12-01"),
    ])
    assert "2" in out
    assert "其中 1 条是新的" in out


def test_one_important_item_and_one_routine_is_not_a_cluster():
    """The threshold applies per item: a 4/5 plus a 2/5 is one story and one routine filing."""
    out = _text([_item("Y CORP", "merger", 4), _item("Y CORP", "clearance", 2)])
    assert out == ""


def test_both_pages_carry_it_and_pass_the_same_evidence():
    daily_src = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    pages_src = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert daily_src.count("def _company_cluster_note(") == 1
    # Round 454: the call passes the day, not the view, so a filter cannot remove the sentence.
    assert "_company_cluster_note(_day_items)" in daily_src or "_company_cluster_note(items)" in daily_src
    # The front page must pass the unfiltered list, or a repeat halves the cluster away.
    assert '_company_cluster_note([item for item in (payload.get("items") or [])])' in pages_src
