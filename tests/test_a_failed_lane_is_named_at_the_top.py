r"""A lane that failed today is named at the top, and ahead of the lanes that merely went cold.

Round 447. Measured 2026-12-08 by rendering a payload with one lane set to `ok=False`:

    SEC 申报 ✗ HTTP 503 from sec.gov · 最新 2026-12-07（1 天前）

That line was in the **sources table two screens down**. The top of the page said nothing, because `cold_lane_notes`
skipped every entry with `ok` false (`if not entry.get("ok"): continue`) - it only ever described lanes that had
delivered, just not recently.

**A failed lane is strictly worse than a cold one.** A cold lane still delivered what its publisher had; a failed one
delivered nothing today and nobody would know unless they scrolled. The rule this page already follows from round 421
is that a lane the reader cannot see must be named at the top - and a failure is the extreme case of that.

Order matters as well: the failures come first, because they are the reason to distrust the counts that follow.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _payload(*sources):
    return {"date": "2026-12-08", "items": [], "counts": {"items": 0}, "sources": list(sources)}


def _plain(notes):
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", n)).strip() for n in notes]


def test_a_failed_lane_is_named():
    notes = _plain(daily.cold_lane_notes(_payload(
        {"source": "filing", "ok": False, "items": 0, "error": "HTTP 503 from sec.gov"}), "2026-12-08"))
    assert notes
    assert "SEC 申报" in notes[0]
    assert "今天没采到" in notes[0]
    assert "503" in notes[0]


def test_a_failure_comes_before_a_cold_lane():
    notes = _plain(daily.cold_lane_notes(_payload(
        {"source": "clearance", "ok": True, "items": 10, "dataset_updated": "2026-11-30"},
        {"source": "filing", "ok": False, "items": 0, "error": "timeout"}), "2026-12-08"))
    assert len(notes) == 2
    assert "今天没采到" in notes[0]
    assert "FDA 清关" in notes[1]


def test_a_failure_without_an_error_still_says_something():
    """An exception with an empty message must not produce an empty parenthesis."""
    notes = _plain(daily.cold_lane_notes(_payload(
        {"source": "filing", "ok": False, "items": 0, "error": ""}), "2026-12-08"))
    assert "没有跑成" in notes[0]


def test_a_healthy_lane_says_nothing():
    assert daily.cold_lane_notes(_payload(
        {"source": "news", "ok": True, "items": 10, "newest": "2026-12-07"}), "2026-12-08") == []


def test_the_two_pages_get_it_through_the_same_function():
    """`/daily` and `/` both read `cold_lane_notes`; a rule added here reaches both without a second copy."""
    daily_src = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    pages_src = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert daily_src.count("def cold_lane_notes(") == 1
    assert "_daily.cold_lane_notes(" in pages_src
