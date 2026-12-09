r"""The first sentence on the front page says which day the page is from.

Round 386, 20-round page-performance block, mobile round two. The founder's complaint was
「本质上有没有最新的情报，都不是最新的情报」.

Measured 2026-12-07 on the live front page:

    main                     3,491 characters
    newest item published    2026-12-04
    anything from 2026-12-07 0
    staleness note appeared  after 470 characters, below a curated deep record

A reader who left after the first screen never learned the page was yesterday's. The fact now comes **first**, in
one line, before any card:

    今天是 2026-12-07（周一），但最新的一份简报是 2026-12-06 的——差 1 天。
    下面的内容不是今天的新事；每一天自己都标了发布日期。
    这个差距是采集没跑，不是行业停摆，页面上分不清是哪一种，所以只报事实。

**I also tried moving the daily brief above the deep record and reverted it.** The record occupies 271 characters -
about a third of one phone screen - and the reorder broke **17** existing front-door tests for a benefit I could not
measure. The freshness line fixes the complaint; the reorder was my preference, not the reader's need.

**Two of my own defects on the way:** `dt` was never imported in `pages.py` (a `NameError` on first render), and
`"周一二三四五六日"[weekday()]` drew a bare 「周」 for Monday because the list starts with the prefix, not the name.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import importlib  # noqa: E402

from medradar.radar import daily, pages  # noqa: E402


def _with(dates: list[str]):
    """Reload both modules against a temporary radar dir and return the rendered line."""
    tmp = Path(tempfile.mkdtemp())
    (tmp / "daily").mkdir()
    for day in dates:
        (tmp / "daily" / f"{day}.json").write_text(
            json.dumps({"date": day, "items": [], "counts": {"items": 1, "repeats": 0}}), encoding="utf-8")
    previous = os.environ.get("MEDRADAR_RADAR_DIR")
    os.environ["MEDRADAR_RADAR_DIR"] = str(tmp)
    importlib.reload(daily)
    importlib.reload(pages)
    try:
        return pages._landing_freshness()
    finally:
        if previous is None:
            os.environ.pop("MEDRADAR_RADAR_DIR", None)
        else:
            os.environ["MEDRADAR_RADAR_DIR"] = previous
        importlib.reload(daily)
        importlib.reload(pages)


def test_the_line_comes_before_every_card():
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    body = source[source.index("def landing("):]
    # Round 456: both blocks now sit behind _landing_lead(), so the strip must precede that call instead.
    assert body.index("{_landing_freshness()}") < body.index("{_landing_lead()}")


def test_a_day_late_is_stated_with_the_gap():
    html = _with(["2026-12-06"])
    assert "差" in html and "天" in html
    assert "不是今天的新事" in html


def test_it_says_the_page_cannot_tell_why():
    """A gap is either a failed run or a silent holiday; the page must not guess which."""
    html = _with(["2026-12-06"])
    assert "分不清是哪一种" in html
    assert "只报事实" in html


def test_a_fresh_day_says_so_without_alarm():
    """Round 551b. **The assertion was a phrase, and the phrase got shorter.**

    The old banner read 「今天是 2026-12-09（周三），下面的简报就是今天的。」 — measured at 390px, **73px, two lines**,
    on the page whose heading below it already names the day. It now reads 「…（周三）· 这一天的简报。」 and fits one
    line.

    What the test is for is unchanged and is what it should check: a fresh day says which day it is, and it does so
    without the gap wording that only belongs on a stale one.
    """
    today = __import__("datetime").date.today().isoformat()
    html = _with([today])
    assert today in html
    assert "简报" in html
    assert "差" not in html, "a fresh day must not carry the stale-gap wording"


def test_no_files_at_all_is_a_stated_gap_not_a_blank_page():
    html = _with([])
    assert "还没有采集过" in html


def test_the_weekday_is_a_name_not_a_prefix():
    """`"周一二三四五六日"[0]` is 「周」 - the list has to start with the whole word."""
    html = _with(["2026-12-06"])
    assert "周" in html
    for wrong in ("（周）", "（周，"):
        assert wrong not in html


def test_the_lead_is_a_rule_not_a_constant():
    """Round 456 fixed the order by comparison; round 508 removed one of the two things it compared.

    Round 456's reasoning was right for its situation: the deep record was generated the same day, so leading with it
    was right, and a date comparison let it yield when it went stale. Measured 2026-12-09 it had been stale for three
    days and the comparison kept losing, so the front page opened with an apology. The founder's instruction was
    「深度报告也换一下」, and the replacement is built from the briefs on disk - it cannot go stale the way a hand-written
    record does, so the rule is now a constant and says so.
    """
    source = (ROOT / "medradar" / "radar" / "pages.py").read_text(encoding="utf-8")
    assert "def _landing_lead()" in source
    assert "{_landing_lead()}" in source
    lead = source[source.index("def _landing_lead()"):]
    lead = lead[:lead.index(chr(10) + "def ")]
    assert "return _landing_daily() + _landing_tracking()" in lead
    assert "report_day >= newest_brief" not in lead
