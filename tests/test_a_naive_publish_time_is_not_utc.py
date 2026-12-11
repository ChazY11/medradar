"""R30: a naive timestamp is not UTC, and the latency tool must not slice an offset away.

Two parsers assumed UTC for a value with no zone, which produced four negative latencies on production:

    hkex_news            -7.91 h, -7.55 h
    news_prnews_health   -7.67 h, -3.00 h

An offset of ~8 h with a negative sign is a timezone bug: 披露易 publishes in Hong Kong time (dd/mm/YYYY HH:MM,
no zone), so `replace(tzinfo=utc)` recorded every disclosure eight hours late. The event stayed `live`, which is
the number this product is judged on.

The tests pin the four cases that decide the fix, plus the one that keeps it honest: a value that *does* carry an
offset must be left alone, and a source with no measured offset must not get one invented for it.
"""

from __future__ import annotations

from datetime import datetime, timezone

from medradar.intelligence.events.hkex import HKEX_TZ, _iso as hkex_iso
from medradar.intelligence.events.news_rss import SOURCE_TZ, _iso as news_iso
from tools.ops.discovery_latency import _hours


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def test_hkex_local_time_is_hong_kong_time_not_utc():
    """21:14 in Hong Kong is 13:14 UTC. Assuming UTC made it look published after we had already seen it."""
    assert _utc(hkex_iso("08/12/2026 21:14")) == datetime(2026, 12, 8, 13, 14, tzinfo=timezone.utc)
    assert HKEX_TZ.utcoffset(None).total_seconds() == 8 * 3600


def test_hkex_output_carries_no_foreign_offset():
    """Every consumer compares against a UTC instant; a +08:00 value that later gets sliced reads as UTC again."""
    assert hkex_iso("08/12/2026 21:14").endswith("+00:00")


def test_a_naive_pubdate_uses_the_declared_source_offset():
    assert SOURCE_TZ["news_prnews_health"] == 8
    assert _utc(news_iso("Mon, 08 Dec 2026 15:00:00", source_id="news_prnews_health")) == \
        datetime(2026, 12, 8, 7, 0, tzinfo=timezone.utc)


def test_a_pubdate_that_names_its_zone_is_not_shifted():
    assert _utc(news_iso("Mon, 08 Dec 2026 15:00:00 GMT", source_id="news_prnews_health")) == \
        datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)


def test_a_source_without_a_measured_offset_gets_none_invented():
    assert _utc(news_iso("Mon, 08 Dec 2026 15:00:00", source_id="news_mpo")) == \
        datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)


def test_the_latency_helper_keeps_offsets():
    """The measured pairs, after the fix: both become small positive numbers instead of -7.9 h."""
    assert round(_hours("2026-12-08T13:14:00+00:00", "2026-12-08T13:19:33+00:00"), 2) == 0.09
    assert round(_hours("2026-12-08T07:00:00+00:00", "2026-12-08T07:19:42+00:00"), 2) == 0.33


def test_an_offset_is_not_sliced_away():
    """`str(x)[:19]` on an aware value drops the zone and reads as UTC - the bug this round is about."""
    assert round(_hours("2026-12-08T21:14:00+08:00", "2026-12-08T13:19:33+00:00"), 2) == 0.09
