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


def _scored(new: int, important: int, total: int = 36) -> str:
    """`new` unread items, of which `important` score at or above the threshold."""
    items = []
    for index in range(total):
        unread = index < new
        score = 4 if (unread and index < important) else 2
        items.append({"published_raw": "2026-12-04", "importance": score,
                      "repeat_of": (None if unread else "2026-12-01")})
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._quiet_note(items, "2026-12-07"))).strip()


def test_it_says_when_some_unread_items_are_important():
    out = _scored(new=19, important=3)
    assert "其中 3 条" in out
    assert "是重要变化" in out


def test_it_says_when_none_of_them_are():
    """Measured 2026-12-07: 19 unread items scored {1: 5, 2: 12, 3: 2} and every 4/5 was a repeat.

    「行业本身安静」 and 「我们漏了」 are different statements, and a brief that lets a reader confuse them is
    worse than a short brief.
    """
    out = _scored(new=19, important=0)
    assert "没有一条够得上重要变化" in out
    assert "是行业本身安静，不是我们漏了" in out


def test_it_does_not_claim_importance_it_cannot_see():
    """The claim must come from the items' own scores, not from a constant."""
    out = _scored(new=19, important=0)
    assert "其中 0 条" not in out


def test_the_threshold_is_four_and_named_once():
    assert daily._IMPORTANT_AT == 4
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    calls = source.count("_IMPORTANT_AT")
    assert calls >= 2, "the constant must be defined and used"
    assert "important >= 4" not in source, "the number must not be inlined at the comparison"


def test_a_verdict_says_it_could_not_see_a_cold_lane():
    """Round 425. 「没有一条够得上重要变化」 is a statement about the lanes that answered.

    Measured 2026-12-07: the page said that, and one line later said 「FDA 清关 自 2026-11-23 起 14 天」. Two true
    sentences, and a reader joins them into a false one - that the industry was quiet **and** that we could see it.
    """
    out = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._quiet_note(
        [{"published_raw": "2026-12-04", "importance": 2, "repeat_of": None}],
        "2026-12-07", ["FDA 清关"]))).strip()
    assert "只对看得见的那几路成立" in out
    assert "FDA 清关" in out
    assert "看不见它" in out


def test_a_verdict_with_no_cold_lane_says_nothing_about_blindness():
    out = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", daily._quiet_note(
        [{"published_raw": "2026-12-04", "importance": 2, "repeat_of": None}],
        "2026-12-07"))).strip()
    assert "看不见它" not in out
    assert "不是我们漏了" in out


def test_the_cold_lane_rule_has_one_reader_not_two():
    """`cold_lane_notes` is the one place the cold test and its formatting live; `_cold_lanes` must call it."""
    source = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    body = source[source.index("def _cold_lanes("):]
    body = body[: body.index("\ndef ", 10)]
    assert "cold_lane_notes(" in body
    assert "stale_after(" not in body, "the threshold must not be re-read here"


def test_the_lane_note_is_not_escaped_twice():
    """`cold_lane_notes` already escapes the label and emits `<b>`; escaping again shows the tags as text.

    Caught on the front page on 2026-12-07: the clause rendered 「FDA 清关 自 &lt;b&gt;2026-11-23&lt;/b&gt; 起」.
    """
    out = daily._quiet_note(
        [{"published_raw": "2026-12-04", "importance": 2, "repeat_of": None}],
        "2026-12-07",
        daily.cold_lane_notes(
            {"sources": [{"source": "clearance", "ok": True, "items": 10,
                          "newest": "2026-11-22", "dataset_updated": "2026-11-23"}]},
            "2026-12-07"))
    assert "&lt;b&gt;" not in out
    assert "<b>2026-11-23</b>" in out


def test_the_lane_note_carries_the_date_into_the_verdict():
    """So the front page can carry one sentence instead of naming the lane twice."""
    out = daily._quiet_note(
        [{"published_raw": "2026-12-04", "importance": 2, "repeat_of": None}],
        "2026-12-07",
        daily.cold_lane_notes(
            {"sources": [{"source": "clearance", "ok": True, "items": 10,
                          "newest": "2026-11-22", "dataset_updated": "2026-11-23"}]},
            "2026-12-07"))
    assert "2026-11-23" in out
    assert "14 天" in out
