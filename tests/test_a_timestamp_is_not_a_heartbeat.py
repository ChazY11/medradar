"""R111: a source can stop delivering while every timestamp says it is healthy.

R110 found 「节奏 2.0h」 was a configuration the run history did not support. Making that check across all 23 sources found
the same thing twice more, and this time in the field designed to catch it.

Measured on production 2026-12-12:

```
来源静默审计 · 23 个来源 · disabled 1 · late 2 · no-history 9 · ok 6 · silent 3 · stale-history 2

draeger_official   silent         539h  44.9×  12.0h   12.02h  7 OK
news_medcity       silent          73h  24.4×   3.0h       —   0 OK
openalex           silent         140h   5.8×  24.0h       —   1 OK
openfda_maude      stale-history   0.6h   0.3×   2.0h  305.49h  2 OK
openfda_recall     stale-history   0.6h   0.3×   2.0h   24.04h  21 OK
```

The last two are the point: **`last_success_check_at` is fresh (36 minutes) while two consecutive successful runs are 305 and
24 hours apart, against a 2-hour cadence.** A single timestamp cannot see that, so `verdict()` now requires two signals -
the age *and* the observed gap between successful runs - and reports `stale-history` when they disagree.

`no-history 9` is the honest third state: nine sources have a fresh timestamp and no run history at all, so there is no
evidence either way. `openfda_510k` is one of them - it has **zero** successful runs yet a 1-hour-old timestamp.
"""
from __future__ import annotations

from tools.ops.source_silence_audit import verdict


def test_a_fresh_timestamp_does_not_rescue_a_source_that_barely_runs():
    """openfda_maude: 0.6h old, but consecutive runs 305h apart against a 2h cadence."""
    assert verdict(enabled=True, cadence_hours=2, age_hours=0.6,
                   observed_gap_hours=305.49) == "stale-history"


def test_a_fresh_timestamp_with_no_history_is_not_called_healthy():
    assert verdict(enabled=True, cadence_hours=2, age_hours=1, observed_gap_hours=None) == "no-history"


def test_a_genuinely_ok_source_passes_both_signals():
    assert verdict(enabled=True, cadence_hours=6, age_hours=3,
                   observed_gap_hours=6.04) == "ok"


def test_a_disabled_source_is_never_judged():
    assert verdict(enabled=False, cadence_hours=2, age_hours=999) == "disabled"


def test_a_long_absence_is_silent_whatever_the_history_says():
    assert verdict(enabled=True, cadence_hours=12, age_hours=539,
                   observed_gap_hours=12.02) == "silent"


def test_a_source_that_never_succeeded_is_named_as_such():
    assert verdict(enabled=True, cadence_hours=24, age_hours=None) == "never-ran"
