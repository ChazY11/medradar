"""Round 727: a rate limit that names a time belongs to the source, not to the scope.

Measured on production 2026-12-11 05:08-05:19, from the scheduler's own log:

    [openalex] query:device_safety:2026-11-22: source asked for 10278s; not retrying before 2026-12-11T00:00:00+00:00
    [openalex] query:imaging_guidance:2026-11-22: source asked for 10217s; ...
    ... twelve lines, one a minute, each a scope against the same exhausted budget

Round 724 made the moment visible and made the scheduler wait for it. The run itself still walked every remaining
scope, because "this scope failed" and "this source is closed" were the same branch. They are not: twelve scopes are
twelve queries against one budget, so the first answer that names a time applies to all of them.

The test below drives the collector with two scopes and a fetcher that raises `RateLimited(retry_after=…)` on the
first one. Before the change the second scope was fetched and a second failure row was written; now the run stops
and says why.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from medradar.radar.engine import ingest
from medradar.radar.http import RateLimited
from medradar.radar.ledger import ObservationLedger
from medradar.radar.records import Page, Scope

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config" / "radar"


class _TwoScopeAdapter:
    """The minimum a `SourceAdapter` needs, with a fetcher that refuses with a named retry moment."""

    source_id = "openalex"
    label = "OpenAlex"
    adapter_version = "test-1"
    declared_cadence_hours = 24.0
    record_types = ("publication",)

    def __init__(self) -> None:
        self.scopes_planned = 0
        self.pages_fetched: list[str] = []

    def plan(self, ctx) -> list[Scope]:  # noqa: ANN001 - the protocol's context object
        return [Scope(scope_id="query:one", params={}), Scope(scope_id="query:two", params={})]

    def fetch_page(self, ctx, scope, cursor):  # noqa: ANN001
        self.pages_fetched.append(scope.scope_id)
        raise RateLimited("429 Too Many Requests", retry_after=13315.0)

    def map_record(self, record, ctx):  # noqa: ANN001
        raise AssertionError("no record should reach mapping in this test")


class _Fetcher:
    """`ingest` only reads `max_requests` and `stats` from the fetcher."""

    def __init__(self) -> None:
        self.max_requests = 100
        self.stats: dict[str, int] = {"requests": 0}

    def get_text(self, *args, **kwargs):  # pragma: no cover - the adapter raises before this
        raise AssertionError("the adapter owns the fetch")


def _ledger(tmp_path: Path) -> ObservationLedger:
    handle = ObservationLedger(tmp_path / "radar.db")
    handle.ensure_source("openalex", label="OpenAlex", adapter_version="test-1", cadence_hours=24)
    return handle


def test_the_run_stops_at_the_first_scope_that_names_a_retry_moment(tmp_path):
    ledger = _ledger(tmp_path)
    adapter = _TwoScopeAdapter()
    report = ingest([adapter], ledger, taxonomy=None, fetcher=_Fetcher(),
                    trigger="test", limit=0, log=lambda _m: None)
    result = report.sources[0]

    assert adapter.pages_fetched == ["query:one"], "the second scope is the same closed budget"
    assert result["status"] in ("FAILED", "PARTIAL")

    failures = ledger.failures(source="openalex", limit=5)
    assert len(failures) == 1, "one failure row, not one per scope"
    assert failures[0]["kind"] == "RATE_LIMITED"
    assert failures[0]["retry_after_at"], "the moment the source named is stored"


def test_a_transient_failure_still_falls_through_to_the_next_scope(tmp_path):
    """Only a *named* time closes the source. A 500 on one scope says nothing about the next."""

    class _Flaky(_TwoScopeAdapter):
        def fetch_page(self, ctx, scope, cursor):  # noqa: ANN001
            self.pages_fetched.append(scope.scope_id)
            if scope.scope_id == "query:one":
                from medradar.radar.http import FetchError

                raise FetchError("500 Server Error", status=500)
            raise RateLimited("429 Too Many Requests", retry_after=None)

    ledger = _ledger(tmp_path)
    adapter = _Flaky()
    ingest([adapter], ledger, taxonomy=None, fetcher=_Fetcher(), trigger="test", limit=0,
           log=lambda _m: None)
    assert adapter.pages_fetched == ["query:one", "query:two"]

