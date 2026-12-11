"""R108: the first cross-source metric - and it says our detection lags the event by 40 days.

Two sources, joined on the approval number only (no manufacturer fuzzy matching):

* `fda_letter_fact.decision_date` - the date read from the FDA document;
* `intel_event.event_date` / `.first_detected_at` - when the event was dated and when we recorded it.

Measured on production 2026-12-12, 53 pairs:

```
决定→事件       p50 0 · p90 31 · max 229 · 等于 0 的 42 条
事件→我们看见   p10 14 · p50 40 · p90 50 · min 12 · max 56
决定→我们看见   p50 40 · p90 78 · max 271
```

The middle line is the product number this series has been missing: **we record an approval about 40 days after it is
dated**, never faster than 12 and no slower than 56 in this sample. The first line shows the event date usually *is* the
decision date (42 of 53 exactly), so the lag is ours, not a dating ambiguity.
"""
from __future__ import annotations

from datetime import date

from tools.ops.decision_to_event_latency import (parse_iso, parse_letter_date, subject_of,
                                                 summarise)


def test_the_number_is_taken_from_the_title():
    assert subject_of("Covalon Technologies, Ltd. 获 510(k) 清关 K260652：ColActive") == "K260652"
    assert subject_of("Medtronic Neuromodulation 获 PMA 批准 P970004/S458：InterStim") == "P970004"


def test_a_title_without_a_number_is_not_matched():
    """No fuzzy manufacturer matching: an unmatched title must drop out, not borrow another subject."""
    assert subject_of("Some Company announces a new product") is None
    assert subject_of("") is None


def test_the_letter_date_is_read_only_in_the_form_the_agency_writes():
    assert parse_letter_date("October 29, 2026") == date(2026, 10, 29)
    assert parse_letter_date("2026-10-29") is None, "a different format must not be guessed at"
    assert parse_letter_date(None) is None


def test_a_negative_latency_is_counted_not_hidden():
    rows = [{"decision_to_event_days": -3, "event_to_detected_days": 5},
            {"decision_to_event_days": 0, "event_to_detected_days": 40}]
    summary = summarise(rows)
    assert summary["negative"] == 1
    assert summary["zero"] == 1


def test_an_empty_join_reports_zero_pairs_rather_than_a_distribution():
    assert summarise([])["pairs"] == 0
    assert "decision_to_event" not in summarise([])


def test_the_iso_parser_rejects_nonsense():
    assert parse_iso("2026-10-29T12:00:00Z") == date(2026, 10, 29)
    assert parse_iso("not a date") is None
