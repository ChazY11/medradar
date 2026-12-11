"""R40: the precision label contradicted the value, and that is why the ledger had no exact latency at all.

Measured 2026-12-11 on the production ledger, `detection_latency()` reported:

    exact_samples            0        (of 5,000 rows read)
    exact_median_hours       None
    approximate_median_hours 1,740.82 h

So the only latency the ledger could state was an *approximate* median - one number merging live and backfill
(72 days), which is not the objective function. The cause was in the data, not the arithmetic: rows carrying a
full timestamp were labelled day-precision:

    cninfo_announcements   2026-12-08T08:42:09+00:00   labelled "date"
    mhra_alerts            2026-12-08T13:59:54Z       labelled "date"
    news_mpo               2026-10-30T14:34:49+00:00   labelled "date"

A label that contradicts the value it labels is not a lesser version of the value; it is a second, wrong statement
about it. The value decides, with one guard: a `00:00:00` time is what a day-only date becomes when stored as a
datetime, so it stays approximate rather than becoming a suspiciously exact midnight.

These tests pin both directions - a timestamp labelled `date` counts as exact, and midnight does not.
"""

from __future__ import annotations

from medradar.radar.health import _published_precision


def _row(value: str, label: str) -> dict:
    return {"published_at": value, "published_at_precision": label}


def test_a_full_timestamp_labelled_date_is_actually_exact():
    assert _published_precision(_row("2026-12-08T08:42:09+00:00", "date")) == "datetime"
    assert _published_precision(_row("2026-12-08T13:59:54Z", "date")) == "datetime"
    assert _published_precision(_row("2026-12-08 13:59:54", "date")) == "datetime"


def test_a_day_only_value_stays_approximate():
    assert _published_precision(_row("2026-12-08", "date")) == "day"
    assert _published_precision(_row("1992-03-30", "date")) == "day"


def test_midnight_is_not_evidence_of_precision():
    """A date stored as a datetime becomes 00:00:00; that is a shape, not a measurement."""
    assert _published_precision(_row("2026-12-08T00:00:00+00:00", "date")) == "day"
    assert _published_precision(_row("2026-12-08T00:00:00", "date")) == "day"


def test_an_explicit_datetime_label_is_trusted():
    """A writer that says `datetime` gets the benefit of the doubt - the label agrees with the value there."""
    assert _published_precision(_row("2026-11-16T07:30:00+00:00", "datetime")) == "datetime"
    assert _published_precision(_row("2026-12-08T00:00:00", "datetime")) == "datetime"
