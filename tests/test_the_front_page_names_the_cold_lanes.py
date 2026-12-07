r"""The front page must carry the cold-lane sentence too, not only `/daily`.

Round 421. Round 420 added `_cold_lanes` to `/daily` and left the front page saying 「36 条，其中 16 条能挂到已建档的
企业上」 - a true and reassuring count - while the openFDA 510(k) lane had published nothing for fourteen days.

The founder's reader has ten minutes and opens `/`. If the fact that a lane is dark lives only one click away, the
reader described in the acceptance criterion does not learn it.

This file asserts the **placement**, because `_cold_lanes` itself is already covered by
`test_a_cold_lane_is_named_at_the_top.py`. Local runs have no brief data (`daily.available_dates()` is empty on a
machine without the store), so the rendered page cannot be checked here - the placement can.
"""

from __future__ import annotations

import re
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


def test_the_front_page_calls_the_cold_lane_sentence():
    body = _landing_body()
    assert "_daily._cold_lanes(payload, dates[0])" in body


def test_it_sits_before_the_item_list():
    """A reader scrolling the card meets the warning before the headlines."""
    body = _landing_body()
    cold = body.index("_cold_lanes(")
    listing = body.index("daily-list")
    assert cold < listing


def test_the_payload_passed_is_the_one_the_page_already_loaded():
    """No second read of the brief file: the same `payload` the headlines come from."""
    body = _landing_body()
    assert "payload = _daily.load(dates[0])" in body
    assert "_cold_lanes(payload" in body


def test_the_front_page_still_returns_nothing_without_a_brief():
    """The guard order must not turn an empty day into a card with a warning and no content."""
    body = _landing_body()
    guard = body.index("if not payload:")
    cold = body.index("_cold_lanes(")
    assert guard < cold, "the empty-brief guard must come first"


def test_the_page_does_not_import_a_second_copy_of_the_rule():
    """One rule, one place: the front page must call `daily._cold_lanes`, not re-derive the thresholds."""
    body = _landing_body()
    assert "stale_after(" not in body
    assert "STALE_AFTER_DAYS" not in body
