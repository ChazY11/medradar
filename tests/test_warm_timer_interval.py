"""The live warm period must stay inside the snapshot cache TTL but not run every 4 minutes."""

from pathlib import Path

from medradar.tkg.query import SNAPSHOT_CACHE_TTL_SECONDS


def test_warm_timer_has_one_nine_minute_period_inside_snapshot_ttl():
    timer = (Path(__file__).resolve().parents[1] / "deploy" / "ops" / "medradar-warm.timer").read_text(encoding="utf-8")
    assignments = [line for line in timer.splitlines() if line.startswith("OnUnitActiveSec=")]
    assert assignments == ["OnUnitActiveSec=9min"]
    assert 9 * 60 < SNAPSHOT_CACHE_TTL_SECONDS
    # Documented because systemd keeps both values when a drop-in adds a second interval
    # without first clearing the inherited list with an empty assignment.
    assert "resets the list" in timer
