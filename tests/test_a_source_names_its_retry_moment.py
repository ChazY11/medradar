"""Round 724: a source that names its retry moment is not due before then.

`http.py` honours `Retry-After` inside one run. Nothing carried it to the scheduler, so a rate limit was retried on
the generic rule, which *shortens* the interval as failures accumulate:

    measured 2026-12-11, production:  openalex 732 consecutive failures
    its own response header:          retry-after: 13315   (3 h 42 min)
    the retry interval the rule gave: min(24 h, max(0.25 h, 24 h / 732)) = 15 minutes

`source_failure.retry_after_at` was the column meant for the answer and was NULL on every row. These tests pin the
two halves: the moment is recorded from the failure, and the scheduler refuses to call the source due before it.

A deferred source is not a broken one, so the log line says which it is - "deferred until T (the source asked for
it)" - rather than the vaguer "is not due yet" that would make a rate limit look like a cadence.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from medradar.radar.ledger import ObservationLedger
from medradar.radar.scheduler import RadarScheduler

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config" / "radar"


def _ledger(tmp_path: Path) -> ObservationLedger:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("openalex", label="OpenAlex", adapter_version="a1", cadence_hours=24)
    return handle


def _scheduler(tmp_path: Path, handle: ObservationLedger, messages: list[str]) -> RadarScheduler:
    from medradar.radar.graph import open_graph
    from medradar.radar.taxonomy import load_taxonomy

    taxonomy = load_taxonomy(str(CONFIG_DIR))
    graph = open_graph(tmp_path / "graph.db", taxonomy)
    return RadarScheduler(
        paths=None, ledger=handle, graph=graph, taxonomy=taxonomy, log=messages.append,
    )


def test_the_retry_moment_is_persisted_with_the_failure(tmp_path):
    handle = _ledger(tmp_path)
    asked = (datetime.now(timezone.utc) + timedelta(hours=3, minutes=42)).isoformat(timespec="seconds")
    handle.note_source_failure("openalex", run_id="r1", message="429 Too Many Requests",
                               kind="RATE_LIMITED", retryable=True, retry_after_at=asked)

    latest = handle.failures(source="openalex", limit=1)[0]
    assert latest["retry_after_at"] == asked
    assert latest["kind"] == "RATE_LIMITED"


def test_a_source_that_asked_for_later_is_not_due_before_then(tmp_path):
    handle = _ledger(tmp_path)
    asked = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat(timespec="seconds")
    handle.note_source_failure("openalex", run_id="r1", message="429", kind="RATE_LIMITED",
                               retryable=True, retry_after_at=asked)
    # Force the ordinary cadence to be up: without the retry moment this source would be due.
    handle.con.execute("UPDATE source_state SET last_checked_at=? WHERE source_id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds"),
                        "openalex"))
    handle.con.commit()

    messages: list[str] = []
    scheduler = _scheduler(tmp_path, handle, messages)
    assert scheduler._is_due("openalex") is False            # noqa: SLF001 - the predicate is the unit
    assert any("deferred until" in message for message in messages), messages


def test_the_deferral_expires_and_the_source_becomes_due(tmp_path):
    handle = _ledger(tmp_path)
    asked = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat(timespec="seconds")
    handle.note_source_failure("openalex", run_id="r1", message="429", kind="RATE_LIMITED",
                               retryable=True, retry_after_at=asked)
    handle.con.execute("UPDATE source_state SET last_checked_at=? WHERE source_id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds"),
                        "openalex"))
    handle.con.commit()

    messages: list[str] = []
    scheduler = _scheduler(tmp_path, handle, messages)
    assert scheduler._is_due("openalex") is True             # noqa: SLF001


def test_a_failure_without_a_retry_moment_keeps_the_old_behaviour(tmp_path):
    """A 500 or a timeout says nothing about when to return; the cadence rule still decides."""
    handle = _ledger(tmp_path)
    handle.note_source_failure("openalex", run_id="r1", message="503", kind="HTTP_ERROR", retryable=True)
    handle.con.execute("UPDATE source_state SET last_checked_at=? WHERE source_id=?",
                       ((datetime.now(timezone.utc) - timedelta(days=2)).isoformat(timespec="seconds"),
                        "openalex"))
    handle.con.commit()
    messages: list[str] = []
    scheduler = _scheduler(tmp_path, handle, messages)
    assert scheduler._is_due("openalex") is True              # noqa: SLF001
    assert not any("deferred" in message for message in messages)
