from __future__ import annotations

from datetime import timedelta

from medradar.radar.watermark import clamp_future, utc_today
from medradar.radar.ledger import ObservationLedger


def test_clamp_future_watermark_preserves_past_and_present():
    today = utc_today()
    future = (today + timedelta(days=10)).isoformat()
    assert clamp_future(future) == today.isoformat()
    past = (today - timedelta(days=3)).isoformat()
    assert clamp_future(past) == past
    assert clamp_future(today.isoformat()) == today.isoformat()


def test_inclusive_observation_is_clamped_after_the_plus_one_shift(tmp_path):
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("s", label="S", adapter_version="a", cadence_hours=12)
    today = utc_today().isoformat()
    ledger.set_watermark("s", today, inclusive_observation=True, clamp_future_value=True)
    assert ledger.get_source_state("s")["watermark"] == today
    ledger.close()
