r"""The front page names two routes a ten-minute reader takes, and neither needs a scroll through 22 screens.

Round 471. Measured 2026-12-08 on the live site, the three paths a reader can take:

    /                              4,086 字  ≈ 7 手機屏
    /daily/2026-12-08?only=important   2,635 字  ≈ 4 屏
    /daily/2026-12-08             12,918 字  ≈ 22 屏

The front page mentioned 「全在今天这份简报」 - a link to 22 screens - and offered nothing shorter. A reader who wants
only the important ones, or the 23rd item that the count sentence names, had to arrive and scroll.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PAGES = ROOT / "medradar" / "radar" / "pages.py"


def _front_body() -> str:
    source = PAGES.read_text(encoding="utf-8")
    body = source[source.index("def _landing_daily("):]
    return body[:body.index("\ndef ")]


def test_the_front_page_offers_the_filtered_brief():
    """The measured gap: `only=important` was reachable from `/daily` and nowhere on `/`."""
    body = _front_body()
    assert "only=important" in body


def test_the_front_page_offers_the_full_brief_too():
    body = _front_body()
    assert "_day_url" in body, "the URL is built into a variable so the link audit can read it"


def test_it_does_not_promise_a_screen_count_it_cannot_compute():
    """The first version wrote 「约 {(0)} 屏」 - a literal zero in a sentence about length."""
    body = _front_body()
    assert "{(0)}" not in body


def test_both_links_sit_inside_the_more_block():
    """They belong to 「这一天一共 N 条，这里放前 M 条」, not to the verdict.

    Sliced to the end of the assignment, not to the next newline - the assignment continues across lines that each
    begin with four spaces, which is exactly where a naive slice stops.
    """
    body = _front_body()
    start = body.index("more = (")
    rest = body[start:]
    end = rest.index("</p>')") + len("</p>')")
    more = rest[:end]
    assert "{_day_url}?only=important" in more
    assert "{_day_url}" in more


def test_the_slash_daily_index_also_carries_the_filter():
    """Round 451 put it there; both entry points must keep it or the reader loses it on a different arrival path."""
    source = PAGES.read_text(encoding="utf-8")
    daily = (ROOT / "medradar" / "radar" / "daily.py").read_text(encoding="utf-8")
    assert "?only=important" in daily
    assert "only=important" in source
