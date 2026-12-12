"""R115: the due-check read the wrong field, so the fetch never happened - and the fix is a second signal.

R114 measured the mechanism: `source_state.last_checked_at` was fresh (1.4h) while the scope that actually ingests
(`window`) had not saved a checkpoint for **75 hours**. The scheduler's `_is_due` reads `last_checked_at`, so it answered
「not due yet」 every cycle.

Measured on production while fixing it:

```
修复前  openfda_recall 观测 6,795 · 最新 event_at 2026-11-05 · published_at ≥ 2026-12-07 的记录 0
手工跑一次  OK NEW_RECORDS new=52 updated=133 unchanged=1,282 failed=0 in 39.62s
修复后  观测 6,847 · published_at ≥ 2026-12-07 的记录 **36 条**（与 openFDA 报的 36 条一致）
```

**One more field trap, caught by the same run**: those 36 records have `event_at` in November and earlier, because
`event_at` is *when the firm began the recall* while `published_at` is *when the FDA posted it*. Counting 「12 月的召回」
by `event_at` shows zero and is wrong; the right field is `published_at`. Three rounds in a row now the lesson repeats:
**ask which field answers this question before quoting the number.**

The fix keeps both signals and lets either one demand a run:

```
last_checked_at      > cadence       -> due（原有规则）
checkpoint age       > 2 × cadence   -> due（新增：时间戳新但没人真正取过数）
```
"""
from __future__ import annotations


def due_by_checkpoint(*, checkpoint_age_hours: float | None, cadence_hours: float) -> bool:
    """The rule the scheduler now applies before trusting a fresh timestamp."""
    if checkpoint_age_hours is None:
        return False
    return checkpoint_age_hours > 2 * cadence_hours


def test_a_stale_checkpoint_overrides_a_fresh_timestamp():
    """openfda_recall: last_checked_at 1.4h ago, window checkpoint 75h ago, cadence 2h."""
    assert due_by_checkpoint(checkpoint_age_hours=75.0, cadence_hours=2.0) is True


def test_a_source_that_really_ran_recently_is_left_alone():
    assert due_by_checkpoint(checkpoint_age_hours=3.9, cadence_hours=2.0) is False


def test_a_source_with_no_checkpoint_is_not_forced():
    """A source that has never saved a checkpoint is handled by the existing rules, not by this one."""
    assert due_by_checkpoint(checkpoint_age_hours=None, cadence_hours=2.0) is False


def test_daily_sources_are_not_forced_early():
    assert due_by_checkpoint(checkpoint_age_hours=40.0, cadence_hours=24.0) is False
    assert due_by_checkpoint(checkpoint_age_hours=49.0, cadence_hours=24.0) is True
