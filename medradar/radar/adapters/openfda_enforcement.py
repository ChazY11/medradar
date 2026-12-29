"""openFDA device-enforcement adapter - FDA's classified recall enforcement reports.

Why this source exists
----------------------
``openfda_recall`` (``/device/recall.json``) carries the recall action and product
description, but the endpoint does not publish FDA's recall classification.  The
weekly enforcement report (``/device/enforcement.json``) does: ``classification`` is
Class I / II / III, alongside ``center_classification_date`` and ``report_date``.

Measured 2026-12-29 against the live endpoint: 40,821 device enforcement rows,
``meta.last_updated`` 2026-12-16, newest ``report_date`` 2026-12-16
(``Z-0635-2027``, Integra LifeSciences).  One probe row was checked against both
endpoints: enforcement ``recall_number`` Z-0635-2027 / ``event_id`` 100119 equals
recall ``product_res_number`` Z-0635-2027 / ``res_event_number`` 100119.

Identity and duplication policy
-------------------------------
A row is one FDA product recall number (``recall_number``); that is the observation
``official_identifier`` and ``source_record_id`` is ``enforcement:<recall_number>``.
The observation is stored under its own source id, so it never overwrites the recall
observation.  Both official identifiers (``FDA_RECALL_PRODUCT`` and
``FDA_RECALL_EVENT``) are written so the unified event layer can join the two
independent observations by identifier, exactly as ``engine.dedupe_report`` describes.

Time semantics
--------------
* ``recall_initiation_date`` -> ``event_at`` (when the firm began the action)
* ``report_date``            -> ``published_at`` (when FDA published this enforcement row)
* ``center_classification_date`` -> payload only (classification date, not publication)
* ``first_observed_at``      -> written by the ledger from the real clock at ingest; an old
                                 enforcement row imported today is honestly old and newly observed.

Collection scopes
-----------------
``window``     incremental report_date window with a 30-day overlap; a first ordinary run looks
               back 90 days (762 rows measured on 2026-12-29, one page).
``year:YYYY``  deliberate backfill only (``BACKFILLED`` origin), partitioned by calendar year.
               The endpoint starts 2012-06-20 and no measured year exceeds 3,757 rows, below
               openFDA's skip ceiling (25,000).  Incremental normal runs do not load history.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Mapping, Sequence

from ...data_pipeline.model import SOURCES
from ...data_pipeline.openfda import build_url
from ..adapter import CollectContext
from ..http import OPENFDA_MAX_LIMIT_WITHOUT_KEY
from ..recall import (
    RECALL_EVENT_IDENTIFIER,
    RECALL_PRODUCT_IDENTIFIER,
    recall_event_id,
    recall_product_id,
)
from ..records import MappingResult, Page, RawRecord, Scope, normalize_moment
from ..watermark import utc_today

DEFAULT_BASE = "https://api.fda.gov"
PAGE_SIZE = OPENFDA_MAX_LIMIT_WITHOUT_KEY
WINDOW_OVERLAP_DAYS = 30
#: Ordinary first-run lookback. Measured 2026-12-29: report_date:[20260929 TO 20261229] = 762 rows.
RECENT_DAYS = 90
#: Earliest report_date served by the device enforcement endpoint, measured 2026-12-29: 2012-06-20.
BACKFILL_START_YEAR = 2012
MAX_SKIP = 25000

#: Source fields kept in the hashed observation payload.  Address lines and postal code are
#: deliberately not kept; city/state/country are enough for regulatory context.
ENFORCEMENT_PAYLOAD_FIELDS = (
    "recall_number", "event_id", "classification", "status", "product_type",
    "recalling_firm", "product_description", "reason_for_recall",
    "recall_initiation_date", "center_classification_date", "report_date",
    "distribution_pattern", "product_quantity", "code_info", "more_code_info",
    "initial_firm_notification", "voluntary_mandated", "city", "state", "country",
)


def _plain(value: Any) -> str:
    """Unescape entities, strip real HTML tags, remove zero-width and collapse spaces."""
    import html
    import re

    text = html.unescape(str(value or ""))
    text = re.sub(r"</?[A-Za-z][^>]*>", " ", text)
    text = re.sub(r"[\u200b\u200c\u200d\ufeff]", "", text)
    return " ".join(text.split())


def _plain_payload(raw: Mapping[str, Any], fields: Sequence[str]) -> dict[str, Any]:
    return {field: (_plain(raw.get(field)) if isinstance(raw.get(field), str) else raw.get(field))
            for field in fields}


def _ymd(value: Any) -> str | None:
    """openFDA enforcement dates are YYYYMMDD; return an ISO date or None, never invent one."""
    text = str(value or "").strip()
    if len(text) == 8 and text.isdigit():
        try:
            return date(int(text[:4]), int(text[4:6]), int(text[6:8])).isoformat()
        except ValueError:
            return None
    if len(text) >= 10 and text[4] == "-":
        try:
            return date.fromisoformat(text[:10]).isoformat()
        except ValueError:
            return None
    return None


def _results(data: Any) -> list[dict[str, Any]]:
    if not isinstance(data, dict):
        return []
    rows = data.get("results") or []
    return [row for row in rows if isinstance(row, dict)]


def _total(data: Any) -> int:
    if not isinstance(data, dict):
        return 0
    return int(((data.get("meta") or {}).get("results") or {}).get("total") or 0)


def _max_report_date(rows: Sequence[Mapping[str, Any]]) -> str | None:
    """Newest report_date the source can have covered, as an inclusive ISO date; clamp future rows."""
    today = utc_today()
    dates: list[date] = []
    for row in rows:
        iso = _ymd(row.get("report_date"))
        if not iso:
            continue
        try:
            dates.append(min(date.fromisoformat(iso), today))
        except ValueError:
            continue
    return max(dates).isoformat() if dates else None


def _next_cursor(skip: int, seen: int, total: int, page_size: int) -> str | None:
    following = skip + seen
    if seen < page_size or following >= total or following >= MAX_SKIP:
        return None
    return str(following)


def _is_backfill(ctx: CollectContext) -> bool:
    return str(getattr(ctx, "origin", "") or "") == "BACKFILLED" or str(
        getattr(ctx, "phase", "") or ""
    ) == "HISTORICAL_BACKFILL"


def _window_start(watermark: str | None) -> date:
    """Lower bound of the incremental report_date window (inclusive), with late-post overlap."""
    today = utc_today()
    if watermark:
        normalized = normalize_moment(watermark)[0]
        if normalized:
            try:
                anchor = date.fromisoformat(str(normalized)[:10])
                return min(anchor - timedelta(days=WINDOW_OVERLAP_DAYS), today)
            except ValueError:
                pass
    return today - timedelta(days=RECENT_DAYS)


class OpenFDAEnforcementAdapter:
    source_id = "openfda_enforcement"
    label = "FDA device enforcement reports (openFDA)"
    adapter_version = "radar-openfda-enforcement-1"
    declared_cadence_hours = 24.0
    record_types = ("regulatory_record",)

    def __init__(self, taxonomy, *, base: str = DEFAULT_BASE,
                 page_size: int = PAGE_SIZE) -> None:
        self.taxonomy = taxonomy
        self.base = base.rstrip("/")
        self.page_size = min(int(page_size), OPENFDA_MAX_LIMIT_WITHOUT_KEY)

    # --------------------------------------------------------------------- plan
    def plan(self, ctx: CollectContext) -> list[Scope]:
        if _is_backfill(ctx):
            today = utc_today()
            return [Scope("year:" + str(year))
                    for year in range(BACKFILL_START_YEAR, today.year + 1)]
        return [Scope("window")]

    # -------------------------------------------------------------------- fetch
    def fetch_page(self, ctx: CollectContext, scope: Scope, cursor: str | None) -> Page:
        if scope.scope_id == "window":
            since = _window_start(ctx.watermark)
            today = utc_today()
            search = ("report_date:[" + since.strftime("%Y%m%d") + " TO "
                      + today.strftime("%Y%m%d") + "]")
            return self._search_page(ctx, cursor, search,
                                     "report_date window since " + since.isoformat())
        if scope.scope_id.startswith("year:"):
            try:
                year = int(scope.scope_id.split(":", 1)[1])
            except ValueError as error:
                raise ValueError("unknown enforcement scope " + repr(scope.scope_id)) from error
            search = ("report_date:[" + str(year) + "0101 TO " + str(year) + "1231]")
            return self._search_page(ctx, cursor, search, "report_date year " + str(year))
        raise ValueError("unknown scope " + repr(scope.scope_id))

    def _search_page(self, ctx: CollectContext, cursor: str | None, search: str,
                     label: str) -> Page:
        skip = int(cursor or 0)
        params = {
            "search": search,
            "limit": self.page_size,
            "skip": skip,
            "sort": "report_date:asc",
        }
        # openFDA answers 404 for a search with no matches (e.g. a pre-history year or an empty
        # window). That is a legitimate empty result, not a source failure.
        data = ctx.fetcher.get_json(
            build_url(self.base, SOURCES[self.source_id].endpoint, params),
            allow_not_found=True,
        )
        rows = _results(data)
        total = _total(data)
        records = [record for row in rows if (record := self._record(row))]
        next_cursor = _next_cursor(skip, len(rows), total, self.page_size)
        return Page(records=records, next_cursor=next_cursor,
                    watermark=_max_report_date(rows), watermark_inclusive=True,
                    note=label + ": " + str(len(rows)) + " of " + str(total) + " rows")

    # ------------------------------------------------------------------- record
    def _record(self, raw: Mapping[str, Any]) -> RawRecord | None:
        identity = recall_product_id(raw)
        if not identity:
            # Without FDA's own recall_number a row cannot be re-identified idempotently.
            return None
        event_id = recall_event_id(raw)
        payload = _plain_payload(raw, ENFORCEMENT_PAYLOAD_FIELDS)
        description = _plain(raw.get("product_description") or "") or "(unnamed product)"
        initiated = normalize_moment(_ymd(raw.get("recall_initiation_date")))
        posted = normalize_moment(_ymd(raw.get("report_date")))
        spec = SOURCES[self.source_id]
        identifiers = [(RECALL_PRODUCT_IDENTIFIER, identity)]
        if event_id:
            identifiers.append((RECALL_EVENT_IDENTIFIER, event_id))
        firm = _plain(raw.get("recalling_firm") or "") or None
        code = str(raw.get("product_code") or "").strip().upper()
        return RawRecord(
            source=self.source_id,
            source_record_id="enforcement:" + identity,
            official_identifier=identity,
            record_type="regulatory_record",
            title=description,
            url=spec.official_url(identity, dict(raw)),
            event_at=initiated[0],
            event_at_precision=initiated[1],
            published_at=posted[0],
            published_at_precision=posted[1],
            source_updated_at=None,
            source_updated_at_precision="unknown",
            payload=payload,
            text=" ".join(filter(None, [
                description,
                _plain(raw.get("reason_for_recall") or ""),
                _plain(raw.get("code_info") or ""),
                _plain(raw.get("more_code_info") or ""),
            ])),
            extra={
                "organization_hint": firm,
                "organization_role": "regulatory_applicant",
                "product_codes": [code] if code else [],
                "product_hint": description,
                "product_identifier": identity,
                "official_identifier": identity,
                "identifiers": identifiers,
                "published_at_status": "report_date_by_source",
                "enforcement": {
                    "classification": raw.get("classification"),
                    "center_classification_date": raw.get("center_classification_date"),
                    "report_date": raw.get("report_date"),
                    "status": raw.get("status"),
                    "event_id": event_id,
                    "voluntary_mandated": raw.get("voluntary_mandated"),
                },
            },
        )

    # ------------------------------------------------------------------ mapping
    def map_record(self, record: RawRecord, ctx: CollectContext) -> MappingResult:
        from ..classify import RuleMapper

        return RuleMapper(self.taxonomy).map(record)
