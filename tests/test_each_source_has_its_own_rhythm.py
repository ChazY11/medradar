r"""One global staleness threshold is a false alarm dressed as a diagnosis.

Round 409, and this one is mine. Round 407 introduced `STALE_SOURCE_DAYS = 3` as a single number for all five lanes.
The very next deploy reported the exchange as 「这一路已经不是当天的情报了」 because its newest filing was six days
old - **while the exchange was working exactly as designed.**

Measured 2026-12-07, one call with a thirty-day window:

    source_hkex('2026-11-07')  ->  3 rows, dated 2026-11-01 (2) and 2026-11-06 (1)

Three filings across thirty days. HKEX publishes on **company announcements**, not on a schedule; three days is a
normal gap, not a signal. The threshold is now per source, from each lane's observed beat:

    news       3   weekdays, one to five items a day
    filing     3   EDGAR current filings, weekdays
    clearance  5   daily when not frozen; five days still separates a long weekend from a stop
    trial      7   registrations cluster on weekdays but a quiet week is ordinary
    hkex      21   company-driven: three rows across thirty days

The same payload - every source six days stale - now produces three verdicts, which is the point:

    港交所披露易  ✓ 2 条 · 最新 2026-12-01（6 天前）
    行业媒体      ✓ 10 条 · 最新 2026-12-01（6 天前，这一路已经不是当天的情报了）
    临床试验注册  ✓ 10 条 · 最新 2026-12-01（6 天前）

**Identical input, different verdicts, because the sources do not keep the same rhythm.** A single number would have
had to be wrong for four of them.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from medradar.radar import daily  # noqa: E402


def _text(payload, day="2026-12-07"):
    html = daily._sources_block({"sources": payload}, day)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).strip()


def test_every_known_source_has_its_own_threshold():
    for key in ("news", "filing", "clearance", "trial", "hkex"):
        assert key in daily.STALE_AFTER_DAYS, f"{key} would fall back to a number about a different lane"


def test_the_exchange_is_not_called_stale_at_six_days():
    """The false alarm that made this round necessary."""
    out = _text([{"source": "hkex", "ok": True, "items": 2, "newest": "2026-12-01"}])
    assert "6 天前" in out
    assert "已经不是当天的情报了" not in out


def test_the_same_six_days_calls_out_a_weekday_source():
    out = _text([{"source": "news", "ok": True, "items": 10, "newest": "2026-12-01"}])
    assert "已经不是当天的情报了" in out


def test_identical_input_produces_different_verdicts():
    """The whole point: one number could not be right for four of five lanes."""
    payload = [
        {"source": "hkex", "ok": True, "items": 2, "newest": "2026-12-01"},
        {"source": "news", "ok": True, "items": 10, "newest": "2026-12-01"},
        {"source": "trial", "ok": True, "items": 10, "newest": "2026-12-01"},
    ]
    out = _text(payload)
    assert out.count("已经不是当天的情报了") == 1, "exactly one of the three should be called out"


def test_an_unknown_source_still_gets_a_threshold():
    """A newly registered lane must not silently get no check at all."""
    assert daily.stale_after("a-source-added-tomorrow") == daily.STALE_SOURCE_DAYS


def test_the_exchange_threshold_is_backed_by_a_measurement():
    """Twenty-one days is not a guess: three rows over thirty days is the observation."""
    assert daily.STALE_AFTER_DAYS["hkex"] >= 14, (
        "the measured gap was three rows across thirty days; anything under a fortnight repeats the false alarm")
