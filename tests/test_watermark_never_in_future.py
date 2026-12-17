from __future__ import annotations

from datetime import timedelta

from medradar.radar.watermark import clamp_future, utc_today


def test_clamp_future_watermark_preserves_past_and_present():
    today = utc_today()
    future = (today + timedelta(days=10)).isoformat()
    assert clamp_future(future) == today.isoformat()
    past = (today - timedelta(days=3)).isoformat()
    assert clamp_future(past) == past
    assert clamp_future(today.isoformat()) == today.isoformat()
