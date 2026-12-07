"""Offline tests for the openFDA drug enforcement (drug recall) collector.

The collector's whole claim is that a row is traceable and a sweep is either complete or
refused: ``event_date`` is the day the recall started, ``published_at`` is the day FDA
published it, the official ``recall_number`` is the identity, and a page that disagrees
with the reported total writes nothing. These tests pin that contract down and never touch
the network — they replay ``tests/fixtures/drug/enforcement_page1.json``, a recorded
three-row page in which two rows share one FDA ``event_id`` (87512), so the
rows-are-not-records rule is proven on real duplication rather than a story.

Measured on the live endpoint on 2026-12-07, and what the fixture keeps:

* 18,202 rows in total, ``meta.last_updated`` 2026-11-25 (the fixture keeps both);
* ``report_date - recall_initiation_date`` median 28 d, p90 55 d (the fixture's
  ``D-321-2016`` is one of the 83-day examples);
* one FDA event covers several product rows (the fixture's two ``87512`` rows).
"""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from typing import Any

from medradar import collect_drug_recalls
from medradar.db import DB, make_event_id
from medradar.http import BudgetExceeded, HttpError

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "drug"
TODAY = date(2026, 12, 7)
#: ``add_months`` normalises to the first of the month, so 12 months back is 2025-12-01.
WINDOW_START = "2025-12-01"


def load_fixture(name: str) -> dict[str, Any]:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _rows() -> list[dict[str, Any]]:
    return load_fixture("enforcement_page1.json")["results"]


def _record(**overrides: Any) -> dict[str, Any]:
    row = dict(_rows()[0])
    row.update(overrides)
    return row


def _page(total: int, rows: list[dict[str, Any]], skip: int = 0) -> dict[str, Any]:
    return {
        "meta": {
            "last_updated": "2026-11-25",
            "results": {"skip": skip, "limit": 1000, "total": total},
        },
        "results": rows,
    }


class FakeFetcher:
    """Minimal ``Fetcher`` stand-in driven by a ``handler(url, params, refresh, n)``."""

    def __init__(self, handler) -> None:
        self.handler = handler
        self.calls: list[dict] = []
        self.stats = {"requests": 0, "cache_hits": 0, "retries": 0, "errors": 0}

    def get_json(self, url, params=None, refresh=False, **kwargs):
        params = dict(params or {})
        self.calls.append({"url": url, "params": params, "refresh": refresh})
        self.stats["requests"] += 1
        return self.handler(url, params, refresh, len(self.calls))


class DrugRecallNormalisationTests(unittest.TestCase):
    def test_identity_is_the_recall_number_not_the_fda_event(self) -> None:
        first, second = _rows()[0], _rows()[1]
        # Real data: one FDA recall event, two product rows.
        self.assertEqual(first["event_id"], second["event_id"])
        events = [
            collect_drug_recalls.normalize_drug_recall(
                row, company_key=None, track_id=None, as_of="2026-12-07"
            )
            for row in (first, second)
        ]
        self.assertNotEqual(events[0]["event_id"], events[1]["event_id"])
        for row, event in zip((first, second), events):
            self.assertEqual(
                event["event_id"],
                make_event_id(collect_drug_recalls.SOURCE, collect_drug_recalls.KIND,
                              row["recall_number"]),
            )

    def test_event_date_and_publication_date_are_different_days(self) -> None:
        event = collect_drug_recalls.normalize_drug_recall(
            _rows()[0], company_key=None, track_id=None, as_of="2026-12-07"
        )
        self.assertEqual(event["event_date"], "2021-03-15")       # recall_initiation_date
        self.assertEqual(event["published_at"], "2021-06-02")     # report_date
        self.assertEqual(event["available_at"], "2021-06-02")
        self.assertEqual(event["timestamp_quality"], "date")
        self.assertNotEqual(event["event_date"], event["published_at"])

    def test_a_record_without_a_recall_number_is_not_guessed(self) -> None:
        event = collect_drug_recalls.normalize_drug_recall(
            _record(recall_number=""), company_key=None, track_id=None
        )
        self.assertIsNone(event)

    def test_country_is_mapped_but_nothing_else_is(self) -> None:
        def country(value: str) -> str:
            return collect_drug_recalls.normalize_drug_recall(
                _record(country=value), company_key=None, track_id=None
            )["country"]

        self.assertEqual(country("United States"), "US")
        self.assertEqual(country("Canada"), "Canada")   # kept as published, not uppercased
        self.assertEqual(country(""), "")                # no country is not a US guess

    def test_url_is_a_reproducible_query_and_payload_is_valid_json(self) -> None:
        row = _rows()[0]
        event = collect_drug_recalls.normalize_drug_recall(
            row, company_key=None, track_id=None, as_of="2026-12-07"
        )
        self.assertIn("api.fda.gov", event["url"])
        self.assertIn("recall_number", event["url"])
        self.assertEqual(json.loads(event["payload"])["recall_number"], row["recall_number"])
        self.assertLessEqual(len(event["payload"]), 4000)


class DrugRecallCollectorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = DB(Path(self.tmp.name) / "test.sqlite")
        self.addCleanup(self.db.close)

    def _fetcher(self, pages: dict[int, dict[str, Any]] | None = None) -> FakeFetcher:
        pages = pages if pages is not None else {0: _page(3, _rows())}

        def handler(url: str, params: dict[str, Any], refresh: bool, n: int) -> dict[str, Any]:
            return pages.get(int(params.get("skip") or 0), _page(0, []))

        return FakeFetcher(handler)

    def test_one_sweep_reports_completeness(self) -> None:
        stats = collect_drug_recalls.collect(self.db, self._fetcher(), months=12, today=TODAY)
        self.assertEqual(stats["status"], "ok")
        self.assertTrue(stats["complete"])
        self.assertFalse(stats["truncated"])
        self.assertEqual(stats["reported_total"], 3)
        self.assertEqual(stats["pages"], 1)
        self.assertEqual(stats["records"], 3)
        self.assertEqual(stats["events"], 3)
        self.assertEqual(stats["per_kind"], {"drug_recall": 3})
        self.assertEqual(stats["official_last_updated"], "2026-11-25")
        self.assertEqual(stats["requests"], 3)          # two probes + one page
        self.assertEqual(stats["warnings"], [])
        self.assertEqual(self.db.table_count("events"), 3)

    def test_rows_are_not_records(self) -> None:
        stats = collect_drug_recalls.collect(self.db, self._fetcher(), months=12, today=TODAY)
        self.assertEqual(stats["records"], 3)
        self.assertEqual(stats["distinct_recall_events"], 2)
        self.assertEqual(stats["duplicates"], 0)

    def test_classification_counts_keep_not_yet_classified(self) -> None:
        rows = [
            _record(recall_number="D-1", classification="Class I"),
            _record(recall_number="D-2", classification="Class II"),
            _record(recall_number="D-3", classification="Not Yet Classified"),
        ]
        stats = collect_drug_recalls.collect(
            self.db, self._fetcher({0: _page(3, rows)}), months=12, today=TODAY
        )
        # Rows, named as rows: one "Not Yet Classified" is not folded into a class.
        self.assertEqual(
            stats["by_classification_rows"],
            {"Class I": 1, "Class II": 1, "Not Yet Classified": 1},
        )

    def test_short_page_refuses_the_sweep(self) -> None:
        stats = collect_drug_recalls.collect(
            self.db, self._fetcher({0: _page(5, _rows()[:2])}), months=12, today=TODAY
        )
        self.assertEqual(stats["status"], "partial")
        self.assertFalse(stats["complete"])
        self.assertEqual(stats["events"], 0)
        self.assertTrue(any("skip=1000" in warning for warning in stats["warnings"]))
        self.assertEqual(self.db.table_count("events"), 0)

    def test_a_moving_total_refuses_the_sweep(self) -> None:
        pages = {0: _page(3, [_rows()[0]]), 1000: _page(5, [_rows()[1]])}
        stats = collect_drug_recalls.collect(self.db, self._fetcher(pages), months=12, today=TODAY)
        self.assertEqual(stats["status"], "partial")
        self.assertFalse(stats["complete"])
        self.assertTrue(any("moved" in warning for warning in stats["warnings"]))
        self.assertEqual(self.db.table_count("events"), 0)

    def test_a_refused_source_is_never_ok(self) -> None:
        def blocked(url: str, params: dict[str, Any], refresh: bool, n: int) -> dict[str, Any]:
            raise HttpError(403, url, "forbidden")

        stats = collect_drug_recalls.collect(self.db, FakeFetcher(blocked), months=12, today=TODAY)
        self.assertEqual(stats["status"], "unavailable")
        self.assertIn("403", stats["reason"])
        self.assertEqual(self.db.table_count("events"), 0)

        def broke(url: str, params: dict[str, Any], refresh: bool, n: int) -> dict[str, Any]:
            raise BudgetExceeded("request budget 0 exhausted")

        stats = collect_drug_recalls.collect(self.db, FakeFetcher(broke), months=12, today=TODAY)
        self.assertEqual(stats["status"], "partial")
        self.assertIn("budget", stats["reason"])
        self.assertEqual(self.db.table_count("events"), 0)

    def test_limit_is_reported_as_truncated(self) -> None:
        stats = collect_drug_recalls.collect(
            self.db, self._fetcher(), months=12, limit=1, today=TODAY
        )
        self.assertEqual(stats["events"], 1)
        self.assertTrue(stats["truncated"])
        self.assertTrue(stats["complete"])              # a cap is not a failed sweep
        self.assertTrue(any("truncated" in warning for warning in stats["warnings"]))

    def test_a_second_run_adds_no_revision(self) -> None:
        collect_drug_recalls.collect(self.db, self._fetcher(), months=12, today=TODAY)
        before = self.db.event_revision_count()
        stats = collect_drug_recalls.collect(self.db, self._fetcher(), months=12, today=TODAY)
        self.assertEqual(stats["events"], 3)
        self.assertEqual(self.db.table_count("events"), 3)
        self.assertEqual(self.db.event_revision_count(), before)

    def test_only_the_events_table_is_written(self) -> None:
        collect_drug_recalls.collect(self.db, self._fetcher(), months=12, today=TODAY)
        for table in ("companies", "tracks", "prices", "signals"):
            self.assertEqual(self.db.table_count(table), 0, table)

    def test_an_unmatched_firm_is_not_guessed(self) -> None:
        stats = collect_drug_recalls.collect(self.db, self._fetcher(), months=12, today=TODAY)
        self.assertEqual(stats["matched"], 0)
        self.assertEqual(stats["unmatched"], 3)
        # Cardinal Health is a distributor, not a manufacturer in config/companies_drug.json.
        self.assertEqual(
            stats["top_unmatched"][0], {"applicant": "Cardinal Health Inc.", "count": 2}
        )
        rows = self.db.query("SELECT company_key, track_id FROM events")
        self.assertTrue(all(row["company_key"] is None for row in rows))
        self.assertTrue(all(row["track_id"] is None for row in rows))

    def test_the_window_is_the_report_date_range(self) -> None:
        fetcher = self._fetcher()
        stats = collect_drug_recalls.collect(self.db, fetcher, months=12, today=TODAY)
        self.assertEqual(
            stats["window"], {"start": WINDOW_START, "end": "2026-12-07", "months": 12}
        )
        searches = {call["params"]["search"] for call in fetcher.calls}
        self.assertEqual(searches, {"report_date:[20251201 TO 20261207]"})

    def test_zero_records_is_ok_not_unavailable(self) -> None:
        stats = collect_drug_recalls.collect(
            self.db, self._fetcher({0: _page(0, [])}), months=12, today=TODAY
        )
        self.assertEqual(stats["status"], "ok")
        self.assertTrue(stats["complete"])
        self.assertEqual(stats["events"], 0)
        self.assertTrue(any("0 records" in warning for warning in stats["warnings"]))
