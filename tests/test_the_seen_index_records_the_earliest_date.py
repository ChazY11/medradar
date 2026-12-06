r"""The seen-index records the **earliest** date an event ran, and it can move backwards.

Round 366. The cross-date deduplication exists so that a story sitting on a feed for three days prints once. Its
first version wrote the index with `setdefault`, which keeps whichever date happened to run first - and that makes the
word "first" do no work.

**Measured on the box 2026-12-06, with two real briefs:**

    /srv/medradar/intel/daily_collect.py --date 2026-12-06   -> 12 items, 12 events indexed as 2026-12-06
    /srv/medradar/intel/daily_collect.py --date 2026-12-05   -> 13 items, 12 of them already indexed

    _seen.json  {"2026-12-06": 12, "2026-12-05": 1}
    12-06 re-run -> **repeats: 0**

Twelve of the thirteen events had already run, and the brief still reported nothing as a repeat, because their
`first` was pinned to the date that ran first rather than the earliest date they existed. Backfilling history could
never take effect.

**The fix is one line of semantics**: write the date when it is earlier than what is stored, not when nothing is
stored. Verified locally before deploying:

    run 2026-12-06   -> {'abc': '2026-12-06'}
    backfill 12-05   -> {'abc': '2026-12-05'}      moved backwards
    re-run 12-06     -> repeat_of='2026-12-05', repeats=1

This is instrument 1 from `AGENTS.md` in a new costume - a number about the wrong subject. `repeats: 0` looked like
"nothing repeated" and was "the index cannot move".
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTOR = ROOT / "tools" / "daily_collect.py"

_spec = importlib.util.spec_from_file_location("daily_collect_under_test", COLLECTOR)
collect = importlib.util.module_from_spec(_spec)
sys.modules["daily_collect_under_test"] = collect
_spec.loader.exec_module(collect)


def _item(event_id: str = "abc") -> dict:
    return {"event_id": event_id, "title": "T", "kind": "approval", "sources": [], "also_reported_by": []}


def _index(tmp: Path):
    return tmp / "_seen.json"


def test_a_backfill_moves_the_first_date_backwards():
    """The date that matters is the earliest the event ran, not the first time we noticed."""
    with tempfile.TemporaryDirectory() as raw:
        seen = _index(Path(raw))
        collect.apply_seen([_item()], "2026-12-06", seen)
        assert json.loads(seen.read_text(encoding="utf-8"))["abc"] == "2026-12-06"

        collect.apply_seen([_item()], "2026-12-05", seen)
        assert json.loads(seen.read_text(encoding="utf-8"))["abc"] == "2026-12-05"


def test_a_later_run_does_not_move_the_date_forwards():
    with tempfile.TemporaryDirectory() as raw:
        seen = _index(Path(raw))
        collect.apply_seen([_item()], "2026-12-05", seen)
        collect.apply_seen([_item()], "2026-12-06", seen)
        assert json.loads(seen.read_text(encoding="utf-8"))["abc"] == "2026-12-05"


def test_the_same_day_twice_is_not_a_repeat():
    with tempfile.TemporaryDirectory() as raw:
        seen = _index(Path(raw))
        collect.apply_seen([_item()], "2026-12-06", seen)
        items, repeats = collect.apply_seen([_item()], "2026-12-06", seen)
        assert repeats == 0
        assert "repeat_of" not in items[0]


def test_a_later_day_marks_the_repeat_and_names_the_first():
    with tempfile.TemporaryDirectory() as raw:
        seen = _index(Path(raw))
        collect.apply_seen([_item()], "2026-12-05", seen)
        items, repeats = collect.apply_seen([_item()], "2026-12-06", seen)
        assert repeats == 1
        assert items[0]["repeat_of"] == "2026-12-05"


def test_repeats_sort_after_new_items():
    with tempfile.TemporaryDirectory() as raw:
        seen = _index(Path(raw))
        collect.apply_seen([_item("old")], "2026-12-05", seen)
        ordered, _ = collect.apply_seen([_item("old"), _item("new")], "2026-12-06", seen)
        assert ordered[0]["event_id"] == "new"
        assert ordered[-1]["event_id"] == "old"


def test_setdefault_is_not_used_for_the_index():
    """The exact construct that caused this, asserted on the source so it cannot come back."""
    source = COLLECTOR.read_text(encoding="utf-8")
    body = source[source.index("def apply_seen"):]
    assert "seen.setdefault(" not in body
    assert "date < existing" in body


def test_a_backfill_is_flagged_and_does_not_touch_the_index():
    """The collector always reads the current feed, so a past --date labels the file without changing content.

    Measured 2026-12-06: a backfilled 2026-12-05 shared 12 of 13 titles with 2026-12-06, and because it entered the
    index the live page then reported 「12 条是往期已经报过的」 for a day where nothing was old.
    """
    with tempfile.TemporaryDirectory() as raw:
        seen = _index(Path(raw))
        collect.apply_seen([_item()], "2026-12-05", seen, run_date="2026-12-06")
        assert not seen.exists() or json.loads(seen.read_text(encoding="utf-8")) == {}


def test_a_backfill_does_not_mark_anything_as_a_repeat():
    with tempfile.TemporaryDirectory() as raw:
        seen = _index(Path(raw))
        collect.apply_seen([_item("old")], "2026-12-05", seen, run_date="2026-12-05")
        items, repeats = collect.apply_seen([_item("old")], "2026-12-06", seen, run_date="2026-12-06")
        assert repeats == 1
        backfilled, back_repeats = collect.apply_seen([_item("old")], "2026-12-04", seen, run_date="2026-12-06")
        assert back_repeats == 0
        assert "repeat_of" not in backfilled[0]


def test_the_page_announces_a_backfill():
    from medradar.radar import daily

    payload = {"date": "2026-12-05", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": True, "run_date": "2026-12-06",
               "counts": {"items": 0, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": []}
    page = daily.page("2026-12-05", payload, dates=["2026-12-05"])
    assert "这是补录" in page
    assert "2026-12-06" in page


def test_a_real_day_carries_no_banner():
    from medradar.radar import daily

    payload = {"date": "2026-12-06", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": False, "run_date": "2026-12-06",
               "counts": {"items": 0, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": []}
    assert "这是补录" not in daily.page("2026-12-06", payload, dates=["2026-12-06"])


def test_the_banner_says_which_sources_can_answer_for_a_past_date():
    """Measured 2026-12-06, one request each: ClinicalTrials from 2026-11-01 returns 10 studies and from 2026-12-06
    returns 0, so it is date-aware; the SEC current listing and an outlet RSS are not. The first banner said
    「源不提供按历史日期回放」 for all four, which understated what a backfill is worth."""
    from medradar.radar import daily

    payload = {"date": "2026-12-05", "generated_at": "x", "method": "m", "sources": [],
               "backfilled": True, "run_date": "2026-12-06",
               "date_aware_sources": ["trial", "clearance"],
               "snapshot_only_sources": ["filing", "news"],
               "counts": {"items": 0, "linked_to_register": 0, "with_archive_reading": 0, "repeats": 0},
               "items": []}
    page = daily.page("2026-12-05", payload, dates=["2026-12-05"])
    assert "临床试验注册" in page and "FDA 清关" in page
    assert "SEC 申报" in page and "行业媒体" in page
    assert "是真的" in page and "当天的快照" in page


def test_every_source_declares_whether_it_is_date_aware():
    """A source with no declared answer would let the banner make a claim it cannot support."""
    assert set(collect.DATE_AWARE) == set(collect.SOURCES)
    assert collect.DATE_AWARE["trial"] is True
    assert collect.DATE_AWARE["news"] is False
