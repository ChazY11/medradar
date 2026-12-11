"""R110: 「wait for more live events」 is now arithmetic - 24 more, about 12 days at the current rate.

R109 established that the real lag needs `live` events. This measures what the channel produces and when a rate becomes
measurable, so the wait is a dated statement instead of a shrug.

Measured on production 2026-12-12:

```
live 通道 · 全部事件 · 观测 6 天 · 46 条 · 速率 7.67/天（中位 7/天）
live 通道 · regulatory_approval · 观测 3 天 · 6 条 · 速率 2.0/天
  距 30 条还差 24 条 · 按当前速率约 12 天（约 2026-12-22）
```

**Two things this round refuses to do**: extrapolate a trend from six days, and present the date as a promise. The tool
prints 「这是按当前速率的外推，不是承诺」 next to it, because the rate is what may change.

**One finding about the channel itself**: `openfda_510k` has **no** `sync_run` row with status `OK` at all, and
`openfda_pma` has **one** (2026-12-05). Their configured cadence is 2 hours. So the approvals arrive through some other path
- most likely the observations backfilled from `openfda_device` - which is consistent with R109's finding that every paired
approval was `backfill`. **The 2-hour cadence is configured but not evidenced by the run history for those sources**, and
that is the honest reason the live channel is thin: it is not that polling is slow, it is that these two sources barely run.
"""
from __future__ import annotations

from datetime import date, timedelta

from tools.ops.live_channel_throughput import summarise


def test_the_rate_uses_the_observed_span_not_a_calendar_month():
    counts = {"2026-12-08": 4, "2026-12-09": 1, "2026-12-10": 1}
    summary = summarise(counts, target=30)
    assert summary["days_observed"] == 3
    assert summary["events"] == 6
    assert summary["per_day"] == 2.0
    assert summary["remaining"] == 24
    assert summary["eta_days"] == 12.0


def test_zero_output_gives_no_date_rather_than_infinity():
    summary = summarise({}, target=30)
    assert summary["events"] == 0
    assert summary["eta_days"] is None


def test_a_channel_that_already_has_enough_needs_no_wait():
    summary = summarise({"2026-12-11": 40}, target=30)
    assert summary["eta_days"] == 0.0
    assert summary["remaining"] == 0


def test_gaps_in_the_calendar_still_count_as_days():
    """A silent day is a day of the rate, not an absent day - otherwise a pause inflates the rate."""
    counts = {"2026-12-01": 2, "2026-12-11": 2}
    summary = summarise(counts, target=30)
    assert summary["days_observed"] == 11
    assert round(summary["per_day"], 2) == 0.36


def test_the_eta_is_rounded_for_reading():
    summary = summarise({"2026-12-01": 7, "2026-12-02": 7, "2026-12-03": 7}, target=30)
    assert summary["eta_days"] == 1.3
