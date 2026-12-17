from __future__ import annotations

from datetime import timedelta

from medradar.radar.watermark import clamp_future, utc_today
from medradar.radar.ledger import ObservationLedger
import medradar.radar.watermark as watermark


def test_clamp_future_watermark_preserves_past_and_present():
    today = utc_today()
    future = (today + timedelta(days=10)).isoformat()
    assert clamp_future(future) == today.isoformat()
    past = (today - timedelta(days=3)).isoformat()
    assert clamp_future(past) == past
    assert clamp_future(today.isoformat()) == today.isoformat()


def test_inclusive_observation_today_is_stored_as_tomorrow(tmp_path):
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("s", label="S", adapter_version="a", cadence_hours=12)
    today = utc_today()
    ledger.set_watermark("s", today.isoformat(), inclusive_observation=True)
    assert ledger.get_source_state("s")["watermark"] == (today + timedelta(days=1)).isoformat()
    ledger.close()


def test_clamp_future_is_a_public_watermark_helper():
    assert "clamp_future" in watermark.__all__
