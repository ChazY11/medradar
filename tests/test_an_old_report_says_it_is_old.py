r"""A three-day-old report must say it is three days old.

Round 450. Measured 2026-12-08: `/intel` held **one** report, generated `2026-12-06T09:30:00Z`, and printed that
timestamp and nothing else - no age, no statement that the industry has moved since, and no pointer to where today's
events are. The founder's rule 5 is 历史补录必须明标，不许冒充实时发现, and a reader landing on `/intel` had no way to
tell a live desk from an archive.

`_age_note` is that statement, and the measurement that shaped it is the interesting part: the first version computed
`(now - when).days` and printed **「1 天前」** for a record from 2026-12-06 read on 2026-12-08. `timedelta.days`
truncates, and two calendar days had passed. The reader counts days, so the code now compares **dates**.

Three properties are asserted:

* the **date is printed**, not only a computed age, so the claim is checkable without trusting the arithmetic;
* an **unparseable or absent** timestamp produces nothing rather than a guess;
* the sentence points at `/daily`, because a stale archive that does not say where the live events are is a dead end.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import intel  # noqa: E402


def _text(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_an_old_record_says_it_is_not_todays():
    out = _text(intel._age_note("2026-12-06T09:30:00Z"))
    assert "这不是今天写的" in out


def test_it_prints_the_date_so_the_claim_can_be_checked():
    out = _text(intel._age_note("2026-12-06T09:30:00Z"))
    assert "2026-12-06" in out


def test_the_age_counts_calendar_days_not_truncated_seconds():
    """Measured: `(now - when).days` on a 1.6-day gap returned 1, printing 「1 天前」 for a two-day-old record."""
    out = _text(intel._age_note("2026-12-06T09:30:00Z"))
    # 断言的是**行为**（按日历天算，不按被截断的秒数算），不是"今天是几号"。
    # 原来写死 `2 天前`：只要时钟前进一天，这条测试就无故变红（第 180 轮实测：变成了 3 天前）。
    from datetime import date, datetime, timezone

    expected = (datetime.now(timezone.utc).date() - date(2026, 12, 6)).days
    assert f"{expected} 天前" in out, out


def test_it_points_at_where_the_live_events_are():
    out = _text(intel._age_note("2026-12-06T09:30:00Z"))
    assert "/daily" in out or "每日情报" in out


def test_it_says_that_deep_reports_are_not_daily():
    """Otherwise a reader concludes the desk stopped, when the design was never one report per day."""
    out = _text(intel._age_note("2026-12-06T09:30:00Z"))
    assert "不是每天一份" in out


def test_an_absent_or_broken_timestamp_says_nothing():
    assert intel._age_note("") == ""
    assert intel._age_note("garbage") == ""


def test_the_page_prints_it():
    source = (ROOT / "medradar" / "radar" / "intel.py").read_text(encoding="utf-8")
    assert "+ _age_note(generated_at)" in source
