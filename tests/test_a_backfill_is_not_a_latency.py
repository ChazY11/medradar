"""R109: the 40 days was the backfill date, not our detection lag - R108's headline was wrong.

R108 reported 「我们比事件晚 40 天看见批准」 from 53 pairs. Splitting the pairs by `intel_event.discovery_phase` refutes it:

```
配对 53 条 · live 0 条 · backfill 53 条
regulatory_approval 事件：backfill 600 · live 6
那 53 条的 first_detected_at 是同一个瞬间（2026-12-08T15:38:14Z），396 条挤在 12-09
```

So `event_to_detected_days = 40` measured **「批量导入那天减去事件日期」**, which is a fact about when this project started
backfilling, not about the product. With `live = 0`, the honest answer is **「现在测不出真实检测时延」**, and the tool now says
exactly that instead of quoting a number.

The by-source breakdown also had only one group (`openfda_510k`, 53 pairs, cadence 2.0h), so cadence could not have been
blamed either - a 2-hour poll cannot produce a 40-day lag; the 40 days had to come from somewhere else, and it did.
"""
from __future__ import annotations

from tools.ops.decision_to_event_latency import by_source, split_by_phase


def test_backfilled_events_are_separated_from_live_ones():
    rows = [{"source": "a", "phase": "live", "event_to_detected_days": 1},
            {"source": "a", "phase": "backfill", "event_to_detected_days": 40}]
    live, backfill = split_by_phase(rows)
    assert [row["phase"] for row in live] == ["live"]
    assert [row["phase"] for row in backfill] == ["backfill"]


def test_an_unknown_phase_is_treated_as_not_live():
    """A missing phase must never be counted as an observation - it could be a backfill row."""
    live, backfill = split_by_phase([{"source": "a", "event_to_detected_days": 40}])
    assert live == []
    assert len(backfill) == 1


def test_the_by_source_group_marks_a_small_sample():
    groups = by_source([{"source": "openfda_510k", "event_to_detected_days": 40}] * 3)
    assert groups["openfda_510k"]["pairs"] == 3
    assert groups["openfda_510k"]["enough_to_conclude"] is False


def test_the_by_source_group_confirms_a_large_sample():
    groups = by_source([{"source": "openfda_510k", "event_to_detected_days": 5}] * 12)
    assert groups["openfda_510k"]["enough_to_conclude"] is True


def test_a_median_is_computed_per_source_not_across_sources():
    groups = by_source([{"source": "a", "event_to_detected_days": 1},
                        {"source": "b", "event_to_detected_days": 41}])
    assert groups["a"]["median"] == 1
    assert groups["b"]["median"] == 41
