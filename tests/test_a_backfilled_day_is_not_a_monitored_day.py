r"""A backfilled day is not a day the monitoring ran.

Round 381. The strip said 「2 天有简报」 for a window where 2026-12-05 held the 2026-12-06 snapshot under a different
label - counting it as coverage claims a monitoring day we did not have. The founder's rule is 如实说明监测范围与更新
状态; a window that inflates its own coverage is not stating its range.

`coverage()` now returns three states:

    briefed      a brief this pipeline produced for that date
    backfilled   a file that exists but whose contents are the snapshot taken on another day
    missing      no file

and the sentence reads

    最近 5 天里，1 天有简报、1 天是补录，3 天没有采集过。补录那几天用的是采集当天的源快照，算不得「那天我们跑过」；
    没有采集过的那些是「我们没跑」，不是「那天行业没事发生」

The distinction matters more than the count: a reader who counts two briefed days will come back expecting a
monitoring window twice as wide as it is.

**Round 428**: these tests used to render the strip against the real clock, and the file rotted - it passed when
2026-12-05 was inside a three-day window and failed the moment the date rolled to 2026-12-08, which is a test
measuring the calendar rather than the code. Every call now names its own day.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _brief(root: Path, date: str, *, backfilled: bool, items: int = 1) -> None:
    (root / f"{date}.json").write_text(
        json.dumps({"date": date, "items": [], "counts": {"items": items, "repeats": 0},
                    "backfilled": backfilled}),
        encoding="utf-8")


def test_a_backfilled_day_has_its_own_state():
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _brief(root, "2026-12-06", backfilled=False)
        _brief(root, "2026-12-05", backfilled=True)
        rows = {row["date"]: row["state"] for row in daily.coverage(3, root=root, today="2026-12-06")}
        assert rows["2026-12-06"] == "briefed"
        assert rows["2026-12-05"] == "backfilled"
        assert rows["2026-12-04"] == "missing"


def test_the_sentence_counts_three_states_and_only_one_of_them_is_coverage():
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _brief(root, "2026-12-06", backfilled=False)
        _brief(root, "2026-12-05", backfilled=True)
        block = daily._coverage_block(5, root=root, today="2026-12-06")
        assert "天有简报" in block
        assert "1</b> 天是<b>补录</b>" in block
        assert "算不得" in block


def test_a_window_with_no_backfill_does_not_mention_it():
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _brief(root, "2026-12-06", backfilled=False)
        block = daily._coverage_block(3, root=root, today="2026-12-06")
        assert "补录" not in block


def test_the_strip_marks_a_backfilled_day_differently():
    with tempfile.TemporaryDirectory() as raw:
        root = Path(raw)
        _brief(root, "2026-12-06", backfilled=False)
        _brief(root, "2026-12-05", backfilled=True)
        block = daily._coverage_block(3, root=root, today="2026-12-06")
        assert "daily-day-on" in block
        assert "daily-day-backfill" in block
        assert "补录：内容是采集当天的源快照" in block


def test_a_missing_file_is_still_missing_not_backfilled():
    with tempfile.TemporaryDirectory() as raw:
        rows = daily.coverage(2, root=Path(raw), today="2026-12-06")
        assert [row["state"] for row in rows] == ["missing", "missing"]
