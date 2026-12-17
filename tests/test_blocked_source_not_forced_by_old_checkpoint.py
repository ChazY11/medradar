from __future__ import annotations

from datetime import datetime, timedelta, timezone

from medradar.radar.scheduler import RadarScheduler


class _Ledger:
    def __init__(self, *, failures: int, retryable: int, hours_ago: float, checkpoint_age: float):
        self._state = {
            "enabled": 1,
            "last_checked_at": (datetime.now(timezone.utc) - timedelta(hours=hours_ago)).isoformat(timespec="seconds"),
            "cadence_hours": 12.0,
            "consecutive_failures": failures,
        }
        self._retryable = retryable
        self._checkpoint_age = checkpoint_age

    def get_source_state(self, source_id):
        return self._state

    def last_checkpoint_age_hours(self, source_id):
        return self._checkpoint_age

    def failures(self, *, source=None, limit=20):
        return [{"retryable": self._retryable, "kind": "ACCESS_REFUSED"}]


def _scheduler(ledger):
    scheduler = RadarScheduler.__new__(RadarScheduler)
    scheduler.ledger = ledger
    return scheduler


def test_non_retryable_failure_is_not_forced_by_an_old_checkpoint():
    ledger = _Ledger(failures=1985, retryable=0, hours_ago=0.1, checkpoint_age=665.0)
    assert _scheduler(ledger)._is_due("draeger_official") is False


def test_non_retryable_failure_is_retried_after_24_hours():
    ledger = _Ledger(failures=1985, retryable=0, hours_ago=25.0, checkpoint_age=665.0)
    assert _scheduler(ledger)._is_due("draeger_official") is True


def test_healthy_source_with_a_stale_checkpoint_is_still_forced():
    ledger = _Ledger(failures=0, retryable=1, hours_ago=1.0, checkpoint_age=75.0)
    assert _scheduler(ledger)._is_due("openfda_recall") is True
