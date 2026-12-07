r"""A sentence about the publication calendar must not read as a sentence about the industry.

Round 423. The brief's first paragraph said:

    这一天没有真正的新事。

That sentence was **true about the calendar** - `_quiet_note` computes `min(ages)` and on 2026-12-07 the newest item
was published 2026-12-04, so nothing had been *published that day*. It read as **"nothing important happened"**.

Measured on the same brief: **36 items, 19 of them never shown to this reader before.** So the page opened by telling
a reader with ten minutes that there was nothing to read, and then listed nineteen things.

The founder's criterion is that the reader learns the day's material without searching. A first sentence that closes
the page defeats it more thoroughly than a missing sentence.

The fix says which of the two it is, and counts the backlog instead of describing it.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _note(count: int, new: int, day: str = "2026-12-07") -> str:
    items = [
        {"published_raw": "2026-12-04", "repeat_of": (None if index < new else "2026-12-01")}
        for index in range(count)
    ]
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._quiet_note(items, day))).strip()


def test_it_no_longer_says_there_was_no_real_news():
    """The exact wording that told the reader to stop."""
    assert "没有真正的新事" not in _note(36, 19)


def test_it_names_the_calendar_as_the_subject():
    assert "当天发布" in _note(36, 19)


def test_it_counts_the_backlog_rather_than_describing_it():
    out = _note(36, 19)
    assert "19 条" in out
    assert "还没报过的" in out


def test_a_brief_with_nothing_unreported_says_so_plainly():
    out = _note(5, 0)
    assert "也没有还没报过的积压" in out
    assert "19 条" not in out


def test_the_age_is_still_stated():
    """The number the reader checks the claim against must survive the rewording."""
    assert "3 天前" in _note(36, 19)


def test_nothing_is_returned_for_a_fresh_brief():
    """A brief whose newest item is one day old needs no explanation at all."""
    out = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._quiet_note(
        [{"published_raw": "2026-12-06", "repeat_of": None}], "2026-12-07"))).strip()
    assert out == ""
