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
    """Measured: `(now - when).days` on a 1.6-day gap returned 1, printing 「1 天前」 for a two-day-old record.

    Round 540. **The assertion was a time bomb.** It hardcoded 「2 天前」 because the record was 2026-12-06 and the day
    then was 2026-12-08; measured three days later the same call says 「3 天前」 and the test went red with nothing in
    the code changed. The expected gap is computed from the clock now, so the test states the rule instead of the day
    it was written.
    """
    from datetime import datetime, timezone

    stamp = "2026-12-06T09:30:00Z"
    written = datetime.fromisoformat(stamp.replace("Z", "+00:00")).date()
    # **Calendar days, which is the whole point of the name.** My first repair used (now - written).days, which is the
    # truncated elapsed form the original defect was about: 2026-12-06 09:30Z to 2026-12-09 00:09Z is 2 days 14.6 hours,
    # so .days says 2 while the page says 3 and is right. Subtracting dates is the same arithmetic the code uses.
    expected = (datetime.now(timezone.utc).date() - written).days
    out = _text(intel._age_note(stamp))
    assert f"{expected} 天前" in out, (expected, out)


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
