"""Round 738 (R18): the two ways a locked ledger used to make things worse.

Measured on production 2026-12-11 04:39-04:41: a repair held the write lock for 1m52s and openalex came back as

    [openalex] adapter crashed: OperationalError: database is locked

filed as ADAPTER_CRASH / retryable / FAILED. Three consequences, and the middle one is why this is a round:

1. a healthy source recorded as broken (openalex never answered because it was never asked);
2. the handler wrote a failure row **to the locked database** - the error path could raise the error it handles
   and take the cycle down;
3. `_is_due` then backs off a source on evidence about our lock, not its behaviour.

The tests below drive `ingest()` with an adapter that raises each error and check what the ledger ends up
believing. The distinction that matters: a transient 500 is a fact about the source, a busy ledger is a fact
about us.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from medradar.radar.engine import _is_ledger_busy, ingest
from medradar.radar.ledger import ObservationLedger
from medradar.radar.records import Scope


class _BusyAdapter:
    source_id = "openalex"
    label = "OpenAlex"
    adapter_version = "test-1"
    declared_cadence_hours = 24.0
    record_types = ("publication",)

    def __init__(self, error: BaseException) -> None:
        self.error = error
        self.calls = 0

    def plan(self, ctx):  # noqa: ANN001
        return [Scope(scope_id="query:one", params={})]

    def fetch_page(self, ctx, scope, cursor):  # noqa: ANN001
        self.calls += 1
        raise self.error

    def map_record(self, record, ctx):  # noqa: ANN001
        raise AssertionError("nothing to map")


class _Fetcher:
    def __init__(self) -> None:
        self.max_requests = 100
        self.stats: dict[str, int] = {"requests": 0}


def _ledger(tmp_path: Path) -> ObservationLedger:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("openalex", label="OpenAlex", adapter_version="test-1", cadence_hours=24)
    return handle


def test_a_busy_ledger_is_recognised_from_the_message():
    assert _is_ledger_busy(sqlite3.OperationalError("database is locked")) is True
    assert _is_ledger_busy(sqlite3.OperationalError("database table is locked: observation")) is True
    assert _is_ledger_busy(sqlite3.OperationalError("disk I/O error")) is False
    assert _is_ledger_busy(ValueError("database is locked")) is False


def test_a_locked_ledger_defers_and_records_no_source_failure(tmp_path):
    ledger = _ledger(tmp_path)
    adapter = _BusyAdapter(sqlite3.OperationalError("database is locked"))
    report = ingest([adapter], ledger, taxonomy=None, fetcher=_Fetcher(), trigger="test", limit=0,
                    log=lambda _m: None)
    source = report.sources[0]
    assert source["status"] == "DEFERRED"
    # The reason has to survive into the result: "deferred" alone does not say whether the source refused or we
    # could not write.
    assert any(item.get("kind") == "LEDGER_BUSY" for item in source["errors"]), source["errors"]
    assert ledger.failures(source="openalex", limit=5) == [], \
        "a lock says nothing about the source, so it must not be filed as its failure"


def test_a_real_adapter_error_is_still_a_failure(tmp_path):
    """The distinction must not swallow genuine breakage: a broken query is about the source (or our schema)."""
    ledger = _ledger(tmp_path)
    adapter = _BusyAdapter(sqlite3.OperationalError("no such table: observation_version"))
    report = ingest([adapter], ledger, taxonomy=None, fetcher=_Fetcher(), trigger="test", limit=0,
                    log=lambda _m: None)
    assert report.sources[0]["status"] == "FAILED"
    failures = ledger.failures(source="openalex", limit=5)
    assert len(failures) == 1
    assert failures[0]["kind"] != "LEDGER_BUSY"


def test_deferral_does_not_touch_consecutive_failures(tmp_path):
    """`_is_due` backs a source off on `consecutive_failures`; a lock must not move that number."""
    ledger = _ledger(tmp_path)
    before = int(ledger.get_source_state("openalex").get("consecutive_failures") or 0)
    adapter = _BusyAdapter(sqlite3.OperationalError("database is locked"))
    ingest([adapter], ledger, taxonomy=None, fetcher=_Fetcher(), trigger="test", limit=0,
           log=lambda _m: None)
    after = int(ledger.get_source_state("openalex").get("consecutive_failures") or 0)
    assert after == before == 0
