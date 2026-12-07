r"""The front page must carry the verdict and the cold-lane fact, not only `/daily`.

Round 421 added the cold-lane sentence to `/`; round 426 folded it into the verdict, because naming the lane twice
(e.g. 「36 条，其中 16 条…」 plus a separate paragraph) spends the page with the least room on a repetition.

Measured 2026-12-07 before either round: `/` read 「36 条，其中 16 条能挂到已建档的企业上」 and nothing else. The
founder's reader has ten minutes and opens `/`; a count with no verdict is not a brief.

These tests assert the **placement and the wiring**, because local runs have no brief data
(`daily.available_dates()` is empty on a machine without the store) and so cannot render the page.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import pages  # noqa: E402


def _landing_body() -> str:
    """The source of `_landing_daily`, without executing it."""
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    start = source.index("def _landing_daily(")
    end = source.index("\ndef ", start + 10)
    return source[start:end]


def test_the_front_page_carries_the_verdict():
    body = _landing_body()
    assert "_daily._quiet_note(" in body


def test_the_verdict_is_given_the_cold_lanes():
    """Without them the page can say 「行业安静」 while a lane has been dark for a fortnight."""
    body = _landing_body()
    assert "_daily.cold_lane_notes(payload, dates[0])" in body


def test_it_sits_before_the_item_list():
    """A reader scrolling the card meets the verdict before the headlines."""
    body = _landing_body()
    verdict = body.index("_daily._quiet_note(")
    listing = body.index("daily-list")
    assert verdict < listing


def test_the_payload_passed_is_the_one_the_page_already_loaded():
    """No second read of the brief file: the same `payload` the headlines come from."""
    body = _landing_body()
    assert "payload = _daily.load(dates[0])" in body
    assert "_quiet_note(items, dates[0]" in body


def test_the_front_page_still_returns_nothing_without_a_brief():
    """The guard order must not turn an empty day into a card with a verdict and no content."""
    body = _landing_body()
    assert body.index("if not payload:") < body.index("_daily._quiet_note(")


def test_the_lane_is_named_once_on_the_front_page():
    """Round 426: the verdict carries the lane, so a separate paragraph would repeat it."""
    body = _landing_body()
    assert "_daily._cold_lanes(" not in body


def test_the_page_does_not_import_a_second_copy_of_the_rule():
    """One rule, one place: the front page must not re-derive the thresholds."""
    body = _landing_body()
    assert "stale_after(" not in body
    assert "STALE_AFTER_DAYS" not in body
