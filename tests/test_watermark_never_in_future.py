from __future__ import annotations

from datetime import timedelta

from medradar.radar.ledger import ObservationLedger
from medradar.radar.watermark import utc_today


def test_set_watermark_clamps_future_dates_to_today(tmp_path):
    ledger = ObservationLedger(tmp_path / "radar.db")
    ledger.ensure_source("s", label="S", adapter_version="a", cadence_hours=12)
    future = (utc_today() + timedelta(days=10)).isoformat()
    ledger.set_watermark("s", future)
    assert ledger.get_source_state("s")["watermark"] == utc_today().isoformat()
    past = (utc_today() - timedelta(days=3)).isoformat()
    ledger.set_watermark("s", past)
    assert ledger.get_source_state("s")["watermark"] == past
    ledger.close()
