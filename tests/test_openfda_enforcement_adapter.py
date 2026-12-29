"""Phase III source audit (2026-12-29): FDA device enforcement reports adapter.

The live endpoint published 40,821 rows (last_updated 2026-12-16); its newest row
Z-0635-2027 / event_id 100119 matches the recall endpoint's product_res_number and
res_event_number. Enforcement adds FDA's Class I/II/III classification, which recall lacks.
"""
from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from medradar.radar.adapters import FACTORIES, DEFAULT_ORDER, build_adapters
from medradar.radar.adapters import openfda_enforcement as oe
from medradar.radar.adapter import CollectContext, run_source
from medradar.radar.ledger import ObservationLedger
from medradar.radar.recall import (
    BASIS_DEVICE_TEXT,
    RECALL_EVENT_IDENTIFIER,
    RECALL_PRODUCT_IDENTIFIER,
    is_recall_payload,
    recall_event_id,
    recall_product_id,
    screen_recall,
)
from medradar.radar.source_health import networks_of
from medradar.radar.taxonomy import load_taxonomy


def _row(**overrides):
    raw = {
        "recall_number": "Z-0635-2027",
        "event_id": "100119",
        "classification": "Class II",
        "status": "Ongoing",
        "product_type": "Devices",
        "recalling_firm": "Integra LifeSciences Corp. &amp; Co.",
        "product_description": "Patient Monitor &amp; <b>Model</b> X1",
        "reason_for_recall": "Endotoxin &amp; limits issue",
        "recall_initiation_date": "20261105",
        "center_classification_date": "20261209",
        "report_date": "20261216",
        "distribution_pattern": "US Nationwide",
        "product_quantity": "96",
        "code_info": "UDI: 00619498625130; All Lots",
        "more_code_info": "",
        "initial_firm_notification": "Letter",
        "voluntary_mandated": "Voluntary: Firm initiated",
        "city": "Princeton",
        "state": "NJ",
        "country": "United States",
        "address_1": "1100 Campus Rd",
        "postal_code": "08540",
    }
    raw.update(overrides)
    return raw


def test_enforcement_record_keeps_action_date_report_date_and_classification():
    adapter = oe.OpenFDAEnforcementAdapter(None)
    record = adapter._record(_row())
    assert record is not None
    assert record.source == "openfda_enforcement"
    assert record.source_record_id == "enforcement:Z-0635-2027"
    assert record.official_identifier == "Z-0635-2027"
    assert record.title == "Patient Monitor & Model X1"
    assert record.event_at == "2026-11-05" and record.event_at_precision == "date"
    assert record.published_at == "2026-12-16" and record.published_at_precision == "date"
    assert record.record_type == "regulatory_record"
    assert record.payload["classification"] == "Class II"
    assert record.payload["recall_initiation_date"] == "20261105"
    assert "address_1" not in record.payload and "postal_code" not in record.payload
    assert record.extra["organization_hint"] == "Integra LifeSciences Corp. & Co."
    kinds = dict(record.extra["identifiers"])
    assert kinds[RECALL_PRODUCT_IDENTIFIER] == "Z-0635-2027"
    assert kinds[RECALL_EVENT_IDENTIFIER] == "100119"
    query = parse_qs(urlsplit(record.url).query)
    assert urlsplit(record.url).path == "/device/enforcement.json"
    assert query["search"] == ['recall_number:"Z-0635-2027"']

    # The shared recall rule recognises enforcement rows without invented aliases.
    assert is_recall_payload(record.payload) is True
    assert recall_product_id(record.payload) == "Z-0635-2027"
    assert recall_event_id(record.payload) == "100119"
    verdict = screen_recall(record.payload)
    assert verdict["in_scope"] is True
    assert verdict["basis"] == BASIS_DEVICE_TEXT


def test_a_row_without_recall_number_is_dropped_not_invented():
    adapter = oe.OpenFDAEnforcementAdapter(None)
    assert adapter._record(_row(recall_number="")) is None


def test_plan_is_a_90_day_window_normally_and_calendar_years_only_for_backfill(monkeypatch):
    monkeypatch.setattr(oe, "utc_today", lambda: date(2026, 12, 29))
    adapter = oe.OpenFDAEnforcementAdapter(None)
    normal = adapter.plan(SimpleNamespace(watermark=None, origin="LIVE", phase=None))
    assert [scope.scope_id for scope in normal] == ["window"]
    backfill = adapter.plan(SimpleNamespace(watermark=None, origin="BACKFILLED", phase=None))
    ids = [scope.scope_id for scope in backfill]
    assert ids[0] == "year:2012" and ids[-1] == "year:2026"
    assert len(ids) == 15


class _FakeFetcher:
    def __init__(self, rows, total=None, version="2026-12-16"):
        self.rows = list(rows)
        self.total = len(self.rows) if total is None else int(total)
        self.version = version
        self.urls = []
        self.queries = []
        self.stats = {"requests": 0}

    @property
    def requests_remaining(self):
        return 100

    def get_json(self, url, **_kwargs):
        self.urls.append(url)
        query = parse_qs(urlsplit(url).query)
        self.queries.append(query)
        self.stats["requests"] += 1
        skip = int((query.get("skip") or ["0"])[0])
        limit = int((query.get("limit") or ["999"])[0])
        return {
            "meta": {"last_updated": self.version, "results": {"total": self.total}},
            "results": self.rows[skip:skip + limit],
        }


def test_window_uses_report_date_overlap_pagination_and_watermark(monkeypatch):
    monkeypatch.setattr(oe, "utc_today", lambda: date(2026, 12, 29))
    rows = [
        _row(recall_number="Z-1", event_id="1", report_date="20261210"),
        _row(recall_number="Z-2", event_id="1", report_date="20261212"),
        _row(recall_number="Z-3", event_id="2", report_date="20261216"),
    ]
    fetcher = _FakeFetcher(rows)
    adapter = oe.OpenFDAEnforcementAdapter(None, page_size=2)
    ctx = SimpleNamespace(fetcher=fetcher, watermark="2026-12-10", origin="LIVE", phase=None)
    scope = adapter.plan(ctx)[0]
    first = adapter.fetch_page(ctx, scope, None)
    assert fetcher.queries[0]["search"] == ["report_date:[20261110 TO 20261229]"]
    assert len(first.records) == 2
    assert first.next_cursor == "2"
    assert first.watermark == "2026-12-12" and first.watermark_inclusive is True
    second = adapter.fetch_page(ctx, scope, first.next_cursor)
    assert len(second.records) == 1 and second.next_cursor is None
    assert second.watermark == "2026-12-16"


def test_backfill_year_scope_is_bounded_by_calendar_year(monkeypatch):
    monkeypatch.setattr(oe, "utc_today", lambda: date(2026, 12, 29))
    fetcher = _FakeFetcher([_row(report_date="20191002")])
    adapter = oe.OpenFDAEnforcementAdapter(None)
    ctx = SimpleNamespace(fetcher=fetcher, watermark=None, origin="BACKFILLED", phase=None)
    scopes = {scope.scope_id: scope for scope in adapter.plan(ctx)}
    page = adapter.fetch_page(ctx, scopes["year:2019"], None)
    assert fetcher.queries[0]["search"] == ["report_date:[20190101 TO 20191231]"]
    assert len(page.records) == 1
    assert page.watermark == "2019-10-02"


def test_empty_prehistory_year_404_is_not_a_failure(monkeypatch):
    monkeypatch.setattr(oe, "utc_today", lambda: date(2026, 12, 29))

    class _NotFoundFetcher(_FakeFetcher):
        def get_json(self, url, **kwargs):
            assert kwargs.get("allow_not_found") is True
            return None

    adapter = oe.OpenFDAEnforcementAdapter(None)
    ctx = SimpleNamespace(fetcher=_NotFoundFetcher([]), watermark=None, origin="BACKFILLED", phase=None)
    page = adapter.fetch_page(ctx, SimpleNamespace(scope_id="year:2011"), None)
    assert page.records == [] and page.next_cursor is None and page.watermark is None


def test_run_source_stores_enforcement_observation_and_both_recall_identifiers(tmp_path):
    adapter = oe.OpenFDAEnforcementAdapter(None)
    ledger = ObservationLedger(tmp_path / "radar.db")
    try:
        result = run_source(adapter, CollectContext(
            fetcher=_FakeFetcher([_row()]), ledger=ledger,
            adapter_version=adapter.adapter_version, log=lambda _m: None,
        ))
        assert result["status"] == "OK"
        assert result["counters"]["records_new"] == 1
        state = ledger.get_source_state("openfda_enforcement")
        # report_date 2026-12-16 inclusive -> exclusive stored bound 2026-12-17.
        assert state["watermark"] == "2026-12-17"
        assert state["enabled"] == 1
        rows = ledger.raw(
            "SELECT kind, value FROM observation_identifier ORDER BY kind"
        )
        pairs = {(row["kind"], row["value"]) for row in rows}
        assert (RECALL_PRODUCT_IDENTIFIER, "Z-0635-2027") in pairs
        assert (RECALL_EVENT_IDENTIFIER, "100119") in pairs
        # A second run is idempotent: same source + same recall_number is one observation.
        run_source(adapter, CollectContext(
            fetcher=_FakeFetcher([_row()]), ledger=ledger,
            adapter_version=adapter.adapter_version, log=lambda _m: None,
        ))
        assert ledger.counts().observations == 1
    finally:
        ledger.close()


def test_enforcement_is_registered_in_config_model_factories_and_regulatory_network():
    root = __import__("pathlib").Path(__file__).resolve().parents[1]
    taxonomy = load_taxonomy(str(root / "config" / "radar"))
    entry = taxonomy.source("openfda_enforcement")
    assert entry is not None and entry["enabled"] is True
    assert entry["adapter"] == "openfda_enforcement"
    assert entry["licence"]["name"]
    assert "openfda_enforcement" in FACTORIES
    assert "openfda_enforcement" in DEFAULT_ORDER
    # Preserve the existing safety-first order asserted by older tests.
    assert DEFAULT_ORDER[:3] == ("openfda_device", "openfda_recall", "openfda_maude")
    built = build_adapters(taxonomy, ["openfda_enforcement"])
    assert [a.source_id for a in built] == ["openfda_enforcement"]
    from medradar.data_pipeline.model import SOURCES
    assert SOURCES["openfda_enforcement"].endpoint == "/device/enforcement.json"
    assert networks_of("openfda_enforcement") == ["C 监管"]
