"""PROMETHEUS Round 37: source health marks Retry-After-deferred sources on /sources."""
from __future__ import annotations

from datetime import datetime, timezone

from medradar.radar.coverage import _deferred_sources


class _Ledger:
    def __init__(self, rows):
        self.rows = rows

    def raw(self, sql, params=()):
        if "source_failure" not in sql:
            raise AssertionError(sql)
        return self.rows


def test_deferred_sources_keeps_only_future_retry_after():
    now = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
    ledger = _Ledger([
        {"source": "openalex", "retry_after_at": "2026-12-18T05:40:00+00:00"},
        {"source": "past_source", "retry_after_at": "2026-12-16T00:00:00+00:00"},
        {"source": "bad_time", "retry_after_at": "not-a-time"},
    ])
    assert _deferred_sources(ledger, now) == {"openalex": "2026-12-18T05:40:00+00:00"}


def test_deferred_sources_handles_missing_table():
    class _Broken:
        def raw(self, sql, params=()):
            raise RuntimeError("no such table: source_failure")

    assert _deferred_sources(_Broken(), datetime.now(timezone.utc)) == {}
