"""openFDA drug enforcement (drug recalls) collector.

Why this source
---------------
``/drug/enforcement.json`` is declared in ``config/sources.json`` but was never wired to a
collector. It is free, needs no API key, and — unlike the device recall endpoint — it
carries ``classification`` (Class I/II/III) and a real ``report_date``, the date FDA
published the recall in its weekly Enforcement Report.

Measured on 2026-12-07 against the live endpoint:

Measured on 2026-12-07 against the live endpoint, reproducible with these queries:

* ``?limit=1`` -> ``meta.results.total`` = 18,202, ``meta.last_updated`` = 2026-11-25;
* ``?count=classification.exact`` -> Class I 1,764 · Class II 14,712 ·
  Class III 1,725 · Not Yet Classified 1;
* ``?search=report_date:[20250101 TO 20261231]&limit=1000`` -> 1,000 rows, 484 distinct
  ``event_id``, and ``report_date - recall_initiation_date``: min 8 d, median 28 d,
  p90 55 d, max 216 d.

Two date fields, two different meanings
---------------------------------------
``event_date`` is ``recall_initiation_date`` (when the recall happened);
``published_at`` / ``available_at`` are ``report_date`` (when the public could read it).
This is the one openFDA family member where those are not the same day, so the row is
honest about latency instead of aliasing a decision date onto a publication date.

What it cannot see
------------------
Recalls that FDA has not published in the Enforcement Report yet (``Not Yet Classified``),
firm press releases issued before classification, non-US regulators, and revisions that
openFDA makes without changing ``meta.last_updated``. The data is updated **weekly**, not
continuously.

Completeness
------------
Every run reports ``reported_total``, ``pages``, ``records`` and ``complete``. A sweep whose
pages disagree with the official total raises :class:`IncompleteSweep` and writes **nothing**:
a partial sweep is never allowed to look like a full one, and a refused source returns
``unavailable`` with the reason rather than a silent ``ok``.

Rows are not records
--------------------
One FDA recall event covers several product rows (measured: 1,000 rows = 484 distinct
``event_id``). Rows are keyed for identity by ``recall_number`` (unique per product); the
FDA ``event_id`` is reported separately as ``distinct_recall_events`` and never conflated
with the row count.
"""

from __future__ import annotations

import sys
import urllib.parse
from collections import Counter
from datetime import date
from typing import Any, Mapping

from .collect_device import _payload
from .config import load_companies, load_tracks
from .db import DB, make_event_id
from .http import BudgetExceeded, Fetcher, HttpError, NotFound
from .util import add_months, iso, parse_date, today_utc, truncate

SOURCE = "openfda_drug_enforcement"
KIND = "drug_recall"
API_URL = "https://api.fda.gov/drug/enforcement.json"
DATE_FIELD = "report_date"
PAGE_LIMIT = 1000
# openFDA refuses to page past this offset; a window larger than it must be split.
SKIP_CAP = 25_000
TOP_UNMATCHED = 5
PAYLOAD_PRIORITY = (
    "recall_number",
    "event_id",
    "recalling_firm",
    "product_description",
    "reason_for_recall",
    "classification",
    "status",
    "recall_initiation_date",
    "report_date",
    "center_classification_date",
    "termination_date",
    "voluntary_mandated",
    "initial_firm_notification",
    "distribution_pattern",
    "product_quantity",
    "code_info",
    "city",
    "state",
    "country",
    "product_type",
)

#: The source emits ``United States``/``USA``; nothing else is normalised
COUNTRY_CODES = {"united states": "US", "usa": "US", "u.s.": "US", "us": "US"}


class IncompleteSweep(RuntimeError):
    """The official total and the pages actually read disagreed."""


def _clean(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _warn(warnings: list[str], message: str) -> None:
    if message not in warnings:
        warnings.append(message)


def _summary_bits(*bits: Any) -> str:
    return "｜".join(str(bit).strip() for bit in bits if bit is not None and str(bit).strip())


def _total_of(payload: Any) -> int:
    meta = (payload or {}).get("meta") or {}
    results = meta.get("results") or {}
    try:
        return int(results.get("total") or 0)
    except (TypeError, ValueError):
        return 0


def _last_updated_of(payload: Any) -> str:
    meta = (payload or {}).get("meta") or {}
    return _clean(meta.get("last_updated"))


def _page_params(search: str, skip: int) -> dict[str, Any]:
    return {"search": search, "limit": PAGE_LIMIT, "skip": skip}


def _range_search(start: date, end: date) -> str:
    """openFDA range query over ``report_date``, e.g. ``report_date:[20251201 TO 20261207]``."""
    return f"{DATE_FIELD}:[{start:%Y%m%d} TO {end:%Y%m%d}]"


def _country(record: Mapping[str, Any]) -> str:
    """``United States`` becomes ``US``; everything else is kept as published.

    The endpoint returns a country name, not a code (``Canada`` 574 rows,
    ``India`` 301, ``Korea (the Republic of)`` 7). Only the one value the rest of
    the store already writes as ``US`` is mapped; the others stay verbatim rather
    than becoming ``CANADA`` beside ``US``. A record with no country keeps no
    country, so the gap is visible instead of being filled in as US.
    """
    raw = _clean(record.get("country"))
    return COUNTRY_CODES.get(raw.lower(), raw) if raw else ""


def _official_url(recall_number: str) -> str:
    """A reproducible, browser-openable query for this record.

    There is no per-record openFDA permalink, and the FDA enforcement-report URL shape
    (``accessdata.fda.gov/...``) was not verified from this environment — see
    ``tests/test_recall_source_spec.py``. A query URL is traceable and claims no more.
    """
    query = urllib.parse.urlencode({"search": f'recall_number:"{recall_number}"', "limit": 1})
    return API_URL + "?" + query


def _probe_total(fetcher: Fetcher, search: str) -> tuple[int, str]:
    """Read the official total twice, bypassing the cache, and keep the larger answer.

    openFDA (Elasticsearch) occasionally answers a *partial shard* result: HTTP 200 with a
    ``total`` about half the real size. Two cache-bypassing probes make the pagination
    decision on the larger value; a dataset never shrinks, so ``max`` is the safe estimator.

    Deliberately not ``collect_device._probe_total``: that one swallows ``HttpError`` and
    returns 0, which would turn a blocked source into "ok, zero records" — the exact
    dishonesty this collector exists to avoid.
    """
    total = 0
    last_updated = ""
    for _attempt in range(2):
        page = fetcher.get_json(API_URL, _page_params(search, 0), refresh=True)
        total = max(total, _total_of(page))
        last_updated = last_updated or _last_updated_of(page)
    return total, last_updated


def _fetch_pages(
    fetcher: Fetcher, search: str, total: int, warnings: list[str]
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Read every page of one window, refusing anything that does not add up."""
    audit: dict[str, Any] = {
        "search": search,
        "reported_total": total,
        "pages": 0,
        "records": 0,
        "complete": False,
    }
    if total == 0:
        audit["complete"] = True
        _warn(warnings, "the endpoint reported 0 records for this window")
        return [], audit
    if total > SKIP_CAP:
        raise IncompleteSweep(
            f"query returns {total} records, above the openFDA skip window of {SKIP_CAP};"
            " narrow the date window instead of accepting a partial sweep"
        )
    rows: list[dict[str, Any]] = []
    skip = 0
    while True:
        try:
            page = fetcher.get_json(API_URL, _page_params(search, skip))
        except NotFound:
            page = {"results": []}
        page_total = _total_of(page)
        if page_total and page_total != total:
            raise IncompleteSweep(
                f"official total moved from {total} to {page_total} during pagination;"
                " refusing a partial sweep"
            )
        batch = [row for row in (page.get("results") or []) if isinstance(row, dict)]
        audit["pages"] += 1
        audit["records"] += len(batch)
        rows.extend(batch)
        if len(rows) >= total:
            break
        if not batch:
            raise IncompleteSweep(
                f"official total says {total} records but the page at skip={skip} was empty"
            )
        skip += PAGE_LIMIT
        if skip > SKIP_CAP:
            raise IncompleteSweep("reached the openFDA skip ceiling before the reported total")
    audit["complete"] = len(rows) >= total
    if not audit["complete"]:
        raise IncompleteSweep(
            f"read {len(rows)} of {total} reported records; refusing a partial sweep"
        )
    return rows, audit


def normalize_drug_recall(
    record: Mapping[str, Any],
    *,
    company_key: str | None,
    track_id: str | None,
    track_zh: str = "未分类",
    as_of: str = "",
) -> dict[str, Any] | None:
    """Turn one ``drug/enforcement`` record into a ``drug_recall`` event row.

    Returns ``None`` when the record carries no ``recall_number``: identity is not guessed.
    """
    recall_number = _clean(record.get("recall_number"))
    if not recall_number:
        return None
    firm = _clean(record.get("recalling_firm"))
    product = _clean(record.get("product_description"))
    reason = _clean(record.get("reason_for_recall"))
    classification = _clean(record.get("classification"))
    recall_status = _clean(record.get("status"))
    quantity = _clean(record.get("product_quantity"))
    event_date = (
        parse_date(record.get("recall_initiation_date"))
        or parse_date(record.get("report_date"))
        or parse_date(record.get("center_classification_date"))
    )
    published = parse_date(record.get("report_date"))
    title = f"{firm or '未知厂商'} 召回：{truncate(product, 90)}"
    summary = _summary_bits(
        track_zh,
        f"分级 {classification}" if classification else "",
        f"状态 {recall_status}" if recall_status else "",
        f"原因 {truncate(reason, 240)}" if reason else "",
        f"批次 {truncate(quantity, 80)}" if quantity else "",
    )
    return {
        "event_id": make_event_id(SOURCE, KIND, recall_number),
        "source": SOURCE,
        "kind": KIND,
        "event_date": iso(event_date),
        "published_at": iso(published),
        "available_at": iso(published),
        "timestamp_quality": "date" if published else "unknown",
        "as_of": as_of,
        "company_key": company_key or None,
        "applicant_raw": firm,
        "country": _country(record),
        "track_id": track_id or None,
        "product_code": None,
        "title": title,
        "summary": truncate(summary, 1200),
        "url": _official_url(recall_number),
        "payload": _payload(record, PAYLOAD_PRIORITY),
    }


def _base_stats(start: date, end: date, months: int, as_of: str) -> dict[str, Any]:
    return {
        "source": SOURCE,
        "status": "ok",
        "reason": "",
        "window": {"start": iso(start), "end": iso(end), "months": months},
        "as_of": as_of,
        "official_last_updated": None,
        "reported_total": 0,
        "pages": 0,
        "records": 0,
        "events": 0,
        "per_kind": {},
        "duplicates": 0,
        "conflicts": 0,
        "distinct_recall_events": 0,
        "missing_identity": 0,
        "truncated": False,
        "complete": False,
        "by_classification_rows": {},
        "matched": 0,
        "match_rate": 0.0,
        "unmatched": 0,
        "track_matched": 0,
        "track_match_rate": 0.0,
        "top_unmatched": [],
        "timestamp_quality": "date",
        "requests": 0,
        "cache_hits": 0,
        "warnings": [],
    }


def _refuse(
    stats: dict[str, Any], status: str, reason: str, usage: dict[str, int] | None = None
) -> dict[str, Any]:
    """Record a refusal: no events are written and the reason is never hidden."""
    stats["status"] = status
    stats["reason"] = reason
    stats["complete"] = False
    stats["events"] = 0
    stats["per_kind"] = {}
    if usage:
        stats.update(usage)
    _warn(stats["warnings"], reason)
    print(f"[drug_recalls] {status}: {reason}", file=sys.stderr)
    return stats


def collect(
    db: DB,
    fetcher: Fetcher,
    months: int = 120,
    limit: int = 0,
    today: date | None = None,
    **_: Any,
) -> dict[str, Any]:
    """Collect openFDA drug recalls into ``db``; returns a JSON-serialisable stats dict.

    Writes only to the ``events`` table. ``months`` is the ``report_date`` window, ``limit``
    caps how many events are written (reported as ``truncated``), and ``today`` is an
    injection point for offline tests.
    """
    end = today or today_utc()
    span = max(1, int(months or 1))
    start = add_months(end, -span)
    as_of = iso(end)
    search = _range_search(start, end)
    stats = _base_stats(start, end, span, as_of)
    warnings: list[str] = stats["warnings"]

    requests_before = int(fetcher.stats.get("requests", 0))
    cache_before = int(fetcher.stats.get("cache_hits", 0))

    def usage() -> dict[str, int]:
        return {
            "requests": int(fetcher.stats.get("requests", 0)) - requests_before,
            "cache_hits": int(fetcher.stats.get("cache_hits", 0)) - cache_before,
        }

    try:
        total, last_updated = _probe_total(fetcher, search)
        stats["official_last_updated"] = last_updated or None
        rows, audit = _fetch_pages(fetcher, search, total, warnings)
    except BudgetExceeded as exc:
        return _refuse(
            stats, "partial", f"request budget exhausted ({exc}); nothing written", usage()
        )
    except NotFound:
        rows, audit = [], {"search": search, "reported_total": 0, "pages": 0,
                           "records": 0, "complete": True}
        _warn(warnings, "the endpoint answered 404 (zero matches) for this window")
    except HttpError as exc:
        return _refuse(
            stats, "unavailable",
            f"HTTP {exc.status or 'error'} for {exc.url[:120]}; the source refused or failed",
            usage(),
        )
    except IncompleteSweep as exc:
        return _refuse(stats, "partial", str(exc), usage())

    stats["reported_total"] = int(audit["reported_total"])
    stats["pages"] = int(audit["pages"])
    stats["records"] = int(audit["records"])
    stats["complete"] = bool(audit["complete"])

    company_registry = load_companies("drug")
    track_registry = load_tracks("drug")

    seen: dict[str, dict[str, Any]] = {}
    duplicates = 0
    conflicts = 0
    missing_identity = 0
    classifications: Counter[str] = Counter()
    unmatched: Counter[str] = Counter()
    unmatched_display: dict[str, str] = {}

    for record in rows:
        classification = _clean(record.get("classification"))
        if classification:
            classifications[classification] += 1
        firm = _clean(record.get("recalling_firm"))
        company_key, _score, _alias = company_registry.resolve(firm)
        text = " ".join(
            part for part in (_clean(record.get("product_description")),
                              _clean(record.get("reason_for_recall"))) if part
        )
        track_id = track_registry.match_text(text)
        event = normalize_drug_recall(
            record,
            company_key=company_key,
            track_id=track_id,
            track_zh=track_registry.name_zh(track_id),
            as_of=as_of,
        )
        if event is None:
            missing_identity += 1
            continue
        existing = seen.get(event["event_id"])
        if existing is not None:
            duplicates += 1
            if existing["payload"] != event["payload"]:
                conflicts += 1
                _warn(
                    warnings,
                    "the endpoint returned two different payloads for recall_number "
                    + _clean(record.get("recall_number")),
                )
            continue
        seen[event["event_id"]] = event
        if not company_key and firm:
            key = firm.lower()
            unmatched[key] += 1
            unmatched_display.setdefault(key, firm)

    events = list(seen.values())
    if limit and len(events) > int(limit):
        events = events[: int(limit)]
        stats["truncated"] = True
        _warn(
            warnings,
            f"truncated at {int(limit)} events by --limit; the sweep itself was complete",
        )

    written = db.upsert_events(events) if events else 0

    matched = sum(1 for event in events if event.get("company_key"))
    track_matched = sum(1 for event in events if event.get("track_id"))
    stats.update({
        "events": written,
        "per_kind": {KIND: written},
        "duplicates": duplicates,
        "conflicts": conflicts,
        "distinct_recall_events": len({
            _clean(record.get("event_id")) for record in rows if _clean(record.get("event_id"))
        }),
        "missing_identity": missing_identity,
        "by_classification_rows": dict(classifications),
        "matched": matched,
        "match_rate": round(matched / len(events), 4) if events else 0.0,
        "unmatched": len(events) - matched,
        "track_matched": track_matched,
        "track_match_rate": round(track_matched / len(events), 4) if events else 0.0,
        "top_unmatched": [
            {"applicant": unmatched_display[key], "count": count}
            for key, count in unmatched.most_common(TOP_UNMATCHED)
        ],
    })
    stats.update(usage())
    print(
        f"[drug_recalls] {written} events / {stats['records']} rows / {stats['pages']} pages"
        f" · {stats['distinct_recall_events']} FDA recall events · complete={stats['complete']}",
        file=sys.stderr,
    )
    for message in warnings:
        print(f"[drug_recalls] WARNING: {message}", file=sys.stderr)
    return stats


__all__ = [
    "API_URL",
    "DATE_FIELD",
    "IncompleteSweep",
    "KIND",
    "PAGE_LIMIT",
    "SKIP_CAP",
    "SOURCE",
    "collect",
    "normalize_drug_recall",
]
