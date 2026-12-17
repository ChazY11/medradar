from __future__ import annotations

from pathlib import Path

from medradar.radar.adapter import CollectContext, run_source
from medradar.radar.ledger import ObservationLedger
from medradar.radar.records import MappingResult, Page, RawRecord, Scope

CONFIG_DIR = Path(__file__).resolve().parents[1] / "config" / "radar"


class _Fetcher:
    stats = {"requests": 0, "bytes": 0, "retries": 0, "refusals": 0,
             "rate_limited": 0, "not_found": 0, "failures": 0}

    @property
    def requests_remaining(self) -> int:
        return 100


class _TwoScopeAdapter:
    source_id = "partial_source"
    label = "Partial source"
    adapter_version = "test-1"
    declared_cadence_hours = 24.0
    record_types = ("publication",)

    def plan(self, ctx):
        return [Scope("good"), Scope("bad")]

    def fetch_page(self, ctx, scope, cursor):
        if scope.scope_id == "good":
            record = RawRecord(
                source=self.source_id, source_record_id="p1", official_identifier="p1",
                record_type="publication", title="Partial source record",
                url="https://example.test/p1", published_at="2026-12-17",
                published_at_precision="date", payload={"title": "Partial source record"},
                text="partial source record", extra={})
            return Page(records=[record], next_cursor=None, watermark="2026-12-17",
                        watermark_inclusive=True)
        raise RuntimeError("boom")

    def map_record(self, record, ctx):
        return MappingResult()


def test_a_partial_run_that_produced_records_updates_last_observed_update_at(tmp_path: Path):
    ledger = ObservationLedger(tmp_path / "radar.db")
    try:
        result = run_source(_TwoScopeAdapter(), CollectContext(
            fetcher=_Fetcher(), ledger=ledger, adapter_version="test-1", log=lambda _m: None))
        assert result["status"] == "PARTIAL"
        assert result["counters"]["records_new"] == 1
        state = ledger.get_source_state("partial_source")
        assert state["last_observed_update_at"], (
            "a partial run that yielded a record is an observed update; leaving the timestamp"
            " empty makes the source look quiet")
        # A partial run is not a full success; the failure counter still records the bad scope.
        assert state["consecutive_failures"] == 1
    finally:
        ledger.close()
