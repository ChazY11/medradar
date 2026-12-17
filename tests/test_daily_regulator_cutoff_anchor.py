from __future__ import annotations

from datetime import datetime, timezone

from medradar.intelligence.events import mhra


def test_mhra_fetch_anchors_its_window_to_the_supplied_date():
    rows = [
        {"public_timestamp": "2026-11-30T00:00:00+00:00"},
        {"public_timestamp": "2026-12-12T00:00:00+00:00"},
    ]
    got = mhra.fetch(
        days=7, limit=10, query="", session=lambda url: {"results": rows},
        today=datetime(2026, 12, 13, 23, 59, tzinfo=timezone.utc),
    )
    assert [r["public_timestamp"] for r in got] == ["2026-12-12T00:00:00+00:00"]
