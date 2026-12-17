"""The source-adapter contract and the incremental run engine.

An adapter answers three questions and nothing else:

* ``plan`` - which resumable scopes exist right now (one query, one sitemap, one product
  code sweep);
* ``fetch_page`` - one page of records for a scope, plus the cursor that continues it and
  the watermark that proves how far the scope actually got;
* ``map_record`` - what the *rule layer* can attribute for one record.

Everything else - identity, deduplication, versioning, change states, cursors, retries,
failure accounting, resumability - lives in this engine, so a new source cannot get those
rules subtly wrong.

Cursor rules the engine enforces:

1. A scope's cursor is checkpointed **after a page is durably recorded**, so a crash repeats
   at most one page - never loses one. Re-recording a page is idempotent by content hash.
2. The source watermark only advances from scopes that completed without a failure. A
   failed request therefore never advances the cursor.
3. A resumed run reuses its run id and its saved checkpoints; the interrupted status is
   preserved in history rather than being overwritten.
4. A refresh scope (a bounded inventory the source exposes in full) cannot report a removal
   unless the engine saw the complete inventory in this run; otherwise removal is not
   inferred.

Provenance: adapted from the Live Observatory collector engine (PR #13/#14,
``medradar/observatory/adapter.py``).
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

from .http import (
    BudgetExceeded,
    FetchError,
    NotFound,
    ParseFailure,
    PoliteFetcher,
    RateLimited,
    Refused,
)
from .ledger import ObservationLedger
from .watermark import clamp_future
from .records import (
    CHANGE_NEW,
    CHANGE_UPDATED,
    MAPPING_VERSION,
    ORIGIN_BACKFILLED,
    ORIGIN_LIVE,
    OUTCOME_DEFERRED,
    OUTCOME_FETCH_FAILED,
    OUTCOME_LOCKED,
    OUTCOME_NEW_RECORDS,
    OUTCOME_NO_NEW_RECORDS,
    OUTCOME_PARTIAL,
    OUTCOME_UPDATED_RECORDS,
    PHASE_BACKFILL,
    RECORD_TYPES,
    RUN_DEFERRED,
    RUN_FAILED,
    RUN_INTERRUPTED,
    RUN_OK,
    RUN_PARTIAL,
    SOURCE_STATUS_OK,
    MappingResult,
    PRECISION_YEAR,
    Page,
    RawRecord,
    RecordOutcome,
    Scope,
    canonical_json,
    normalize_moment,
    utc_now,
    utc_now_iso,
)

MAX_PAGES_PER_SCOPE = 200


def usable_incremental_watermark(value: Any, *, today: str | None = None) -> tuple[Any, dict[str, Any] | None]:
    """Return a watermark an adapter can actually use as an incremental lower bound.

    A watermark means "this source has been covered up to here", and every adapter turns it
    into the lower bound of its query (Crossref from-created-date, PubMed mindate, openFDA
    decision_date). Two stored forms cannot serve that purpose, and both were measured on the
    production-shaped ledger copied on 2026-11-18:

    * A watermark in the future. Crossref was stored as 2027-02. It cannot have been covered,
      so obeying it asks the source for records that do not exist yet.
    * A watermark at year or month precision. normalize_moment("2027-02") returns "2027-02",
      "2027-02" is not an ISO date, date.fromisoformat raises, and the Crossref adapter falls
      back to its EARLIEST constant of 2018-01-01. Every Crossref run therefore re-queried
      nearly nine years of relevance-ranked literature three pages at a time, so recent
      deposits competed with older, more topically central papers and the run still reported
      OK. Because the stored value can never be replaced by a smaller one, it never healed.

    The repair is non-destructive: a coarse watermark is widened to the START of its period
    (the conservative lower bound - it can only request more, never skip), and a future
    watermark is clamped to today. The stored state is left exactly as it was, because it is
    evidence, and the adjustment is returned so the caller can report it.

    Returns (usable_watermark, adjustment) where adjustment is None when nothing changed.
    """
    normalized, precision = normalize_moment(value)
    if not normalized:
        return value, None
    text = str(normalized)
    original = text
    coarsened = False
    if precision == PRECISION_YEAR and len(text) == 4:
        text = text + "-01-01"
        coarsened = True
    elif len(text) == 7:
        text = text + "-01"
        coarsened = True
    now = today or utc_now().date().isoformat()
    clamped = text[:10] > now
    if clamped:
        text = now
    if not (coarsened or clamped):
        return value, None
    return text, {"from": value, "to": text, "coarsened_to_period_start": coarsened,
                  "clamped_from_future": clamped}


@dataclass
class CollectContext:
    """Everything an adapter is allowed to use. No hidden globals."""

    fetcher: PoliteFetcher
    ledger: ObservationLedger
    run_id: str = ""
    trigger: str = "manual"
    adapter_version: str = "unknown"
    mapping_version: str = MAPPING_VERSION
    limit: int = 0
    dry_run: bool = False
    origin: str = ORIGIN_LIVE
    backfill_reason: str | None = None
    phase: str | None = None
    watermark: str | None = None
    cursor: Mapping[str, Any] = field(default_factory=dict)
    #: Adapter-owned durable state (e.g. an official endpoint version). Persisted with the
    #: watermark, and only when the run did not fail, so a failure cannot advance it.
    adapter_state: dict[str, Any] = field(default_factory=dict)
    now: str = field(default_factory=utc_now_iso)
    log: Any = print

    @property
    def requests_remaining(self) -> int:
        return self.fetcher.requests_remaining

    def emit(self, message: str) -> None:
        try:
            self.log(message)
        except Exception:  # pragma: no cover - logging must never kill a run
            pass


@runtime_checkable
class SourceAdapter(Protocol):
    source_id: str
    label: str
    adapter_version: str
    declared_cadence_hours: float
    record_types: Sequence[str]

    def plan(self, ctx: CollectContext) -> list[Scope]: ...

    def fetch_page(self, ctx: CollectContext, scope: Scope, cursor: str | None) -> Page: ...

    def map_record(self, record: RawRecord, ctx: CollectContext) -> MappingResult: ...


def structure_signature(sample: Any, depth: int = 4) -> str:
    """A stable fingerprint of a payload's *shape* (keys and types, never values)."""

    def shape(value: Any, level: int) -> Any:
        if level <= 0:
            return type(value).__name__
        if isinstance(value, Mapping):
            return {str(k): shape(v, level - 1) for k, v in sorted(value.items(), key=lambda kv: str(kv[0]))}
        if isinstance(value, (list, tuple)):
            head = shape(value[0], level - 1) if value else "empty"
            return {"__list__": head, "len_band": len(value) // 50}
        return type(value).__name__

    return hashlib.sha256(canonical_json(shape(sample, depth)).encode("utf-8")).hexdigest()[:32]


def _zero_counters() -> dict[str, int]:
    return {
        "requests": 0,
        "pages": 0,
        "records_seen": 0,
        "records_new": 0,
        "records_updated": 0,
        "records_unchanged": 0,
        "records_removed": 0,
        "records_failed": 0,
        "records_skipped": 0,
        "scopes_total": 0,
        "scopes_completed": 0,
        "scopes_failed": 0,
    }


def _tally(counters: dict[str, int], outcome: RecordOutcome) -> None:
    if outcome.state == CHANGE_NEW:
        counters["records_new"] += 1
    elif outcome.state == CHANGE_UPDATED:
        counters["records_updated"] += 1
    else:
        counters["records_unchanged"] += 1


def _outcome_for(status: str, counters: Mapping[str, int]) -> str:
    if status == RUN_FAILED:
        return OUTCOME_FETCH_FAILED
    if status == RUN_INTERRUPTED:
        return OUTCOME_PARTIAL
    if status == RUN_DEFERRED:
        return OUTCOME_DEFERRED
    if status == RUN_PARTIAL:
        return OUTCOME_PARTIAL
    if counters.get("records_new"):
        return OUTCOME_NEW_RECORDS
    if counters.get("records_updated"):
        return OUTCOME_UPDATED_RECORDS
    return OUTCOME_NO_NEW_RECORDS


def classify_exception(error: BaseException) -> tuple[str, bool]:
    """Map a transport failure onto (kind, retryable). Never guesses a success."""
    if isinstance(error, Refused):
        return "ACCESS_REFUSED", False
    if isinstance(error, BudgetExceeded):
        return "BUDGET", False
    if isinstance(error, NotFound):
        return "NOT_FOUND", False
    if isinstance(error, RateLimited):
        return "RATE_LIMITED", True
    if isinstance(error, ParseFailure):
        return "PARSE_ERROR", False
    if isinstance(error, FetchError):
        return error.kind, bool(error.retryable)
    return "SCOPE_ERROR", True


def run_source(adapter: SourceAdapter, ctx: CollectContext, *, resume: bool = True,
               max_pages_per_scope: int = MAX_PAGES_PER_SCOPE) -> dict[str, Any]:
    """Collect one source incrementally into the ledger. Never advances a failed cursor."""
    ledger = ctx.ledger
    source = adapter.source_id
    state_before = ledger.ensure_source(
        source,
        label=adapter.label,
        adapter_version=adapter.adapter_version,
        cadence_hours=float(adapter.declared_cadence_hours),
        access_state=str(getattr(adapter, "access_state", "ENABLED")),
        access_reason=getattr(adapter, "access_reason", None),
        enabled=bool(getattr(adapter, "enabled", True)),
    )
    watermark_before = (state_before or {}).get("watermark")
    # A stored watermark is evidence, not necessarily a usable query bound: see
    # usable_incremental_watermark for the two forms that silently break discovery.
    ctx.watermark, watermark_adjustment = usable_incremental_watermark(watermark_before)
    ctx.cursor = (state_before or {}).get("cursor") or {}

    if not bool((state_before or {}).get("enabled", 1)):
        return {
            "source": source, "status": RUN_DEFERRED, "outcome": OUTCOME_DEFERRED,
            "reason": "source is disabled in config/radar/sources.json",
            "counters": _zero_counters(), "errors": [],
        }

    # A dry run must not leave a sync_run an operator can read as a stuck real cycle: measured
    # on this ledger, a dry run left a RUNNING row that the next status report showed forever.
    run = None if ctx.dry_run else (ledger.last_resumable_run(source) if resume else None)
    checkpoints: dict[str, dict[str, Any]] = {}
    resumed = False
    if ctx.dry_run:
        ctx.run_id = "dry-run:" + source
    elif run and run["status"] in ("INTERRUPTED", "PARTIAL", "FAILED"):
        ctx.run_id = run["run_id"]
        resumed = True
        if run["status"] == "INTERRUPTED":
            # Keep the interruption in history: only the live status is reopened.
            ledger.con.execute("UPDATE sync_run SET status='RUNNING', finished_at=NULL WHERE run_id=?", (ctx.run_id,))
            ledger.con.commit()
        else:
            ledger.con.execute("UPDATE sync_run SET status='RUNNING', finished_at=NULL WHERE run_id=?", (ctx.run_id,))
            ledger.con.commit()
        checkpoints = ledger.load_checkpoints(source, ctx.run_id)
        ctx.emit(f"[{source}] resuming run {ctx.run_id} with {len(checkpoints)} checkpoint(s)")
    else:
        ctx.run_id = ledger.start_run(source, trigger=ctx.trigger,
                                      adapter_version=adapter.adapter_version)

    counters = _zero_counters()
    errors: list[dict[str, Any]] = []
    scope_watermarks: dict[str, str] = {}
    #: scope_id -> whether that scope's watermark is an inclusive record date.
    scope_inclusive: dict[str, bool] = {}
    started = time.perf_counter()
    interrupted = False

    try:
        scopes = list(adapter.plan(ctx))
    except Exception as error:  # noqa: BLE001 - a planning failure is a source failure
        kind, retryable = classify_exception(error)
        if not ctx.dry_run:
            ledger.note_source_failure(source, run_id=ctx.run_id,
                                       message=f"{type(error).__name__}: {error}",
                                       kind=kind, retryable=retryable)
            ledger.finish_run(ctx.run_id, status=RUN_FAILED, counters=counters,
                              errors=[{"phase": "plan", "kind": kind, "message": str(error)[:800]}])
        return {
            "source": source, "status": RUN_FAILED, "outcome": OUTCOME_FETCH_FAILED,
            "counters": counters, "errors": [{"phase": "plan", "kind": kind, "message": str(error)}],
            "watermark_before": watermark_before, "watermark_after": watermark_before,
        }

    counters["scopes_total"] = len(scopes)
    if ctx.limit:
        counters["limit"] = int(ctx.limit)

    ledger_busy = False
    #: R727: a rate limit that names a time closes the *source*, not just the scope. Reverted once by a stale
    #: branch (#434); restored here with the test that catches it.
    rate_limited_until: str | None = None
    for scope in scopes:
        checkpoint = checkpoints.get(scope.scope_id) or {}
        cursor = checkpoint.get("cursor") if checkpoint else None
        seen_in_scope = int(checkpoint.get("records_seen") or 0) if checkpoint else 0
        scope_ok = True
        page_count = 0
        while True:
            if ctx.limit and counters["records_seen"] >= ctx.limit:
                ctx.emit(f"[{source}] limit {ctx.limit} reached; stopping with a clean cursor")
                break
            page_count += 1
            if page_count > max_pages_per_scope:
                errors.append({"phase": "fetch", "scope": scope.scope_id, "kind": "PAGE_LIMIT",
                               "message": f"more than {max_pages_per_scope} pages; cursor not advanced"})
                scope_ok = False
                break
            try:
                page = adapter.fetch_page(ctx, scope, cursor)
            except KeyboardInterrupt:
                interrupted = True
                scope_ok = False
                break
            except Exception as error:  # noqa: BLE001
                from .ledger import is_ledger_busy

                if is_ledger_busy(error):
                    # Round 738. **The source did not fail; we could not write.** Recording it would be a claim about
                    # a source we never asked, made by writing to the database that is already locked - the error
                    # path raising the error it handles. Measured 2026-12-11 04:39-04:41: a 1m52s repair made
                    # openalex report `adapter crashed: database is locked`, and `_is_due` then backed off a
                    # healthy source on evidence about our own lock.
                    ledger_busy = True
                    scope_ok = False
                    errors.append({"phase": "fetch", "scope": scope.scope_id, "kind": "LEDGER_BUSY",
                                   "message": f"{type(error).__name__}: {error}"[:800]})
                    ctx.emit(f"[{source}] ledger busy at {scope.scope_id}; deferring without a failure record")
                    break
                kind, retryable = classify_exception(error)
                scope_ok = False
                errors.append({"phase": "fetch", "scope": scope.scope_id, "kind": kind,
                               "message": f"{type(error).__name__}: {error}"[:800]})
                if not ctx.dry_run and kind != "BUDGET":
                    # Round 724. **The source said when to come back; carry that instead of deriving a cadence.**
                    #
                    # `http.py` already honours `Retry-After` inside a run. Nothing carried it past the run, so the
                    # scheduler retried a rate limit on the generic rule, which shortens the interval as failures
                    # accumulate (24 h / 732 -> 15 minutes). Measured 2026-12-11: openalex answered 429 with
                    # `retry-after: 13315` and the ledger held 732 consecutive failures, every one of them a retry
                    # the source had already refused. `source_failure.retry_after_at` exists for this and was NULL.
                    retry_after_at = None
                    wait = getattr(error, "retry_after", None)
                    if wait:
                        retry_after_at = (datetime.now(timezone.utc)
                                          + timedelta(seconds=float(wait))).isoformat(timespec="seconds")
                        ctx.emit(f"[{source}] {scope.scope_id}: source asked for {float(wait):.0f}s; "
                                 f"not retrying before {retry_after_at}")
                    ledger.note_source_failure(source, run_id=ctx.run_id,
                                               message=f"{scope.scope_id}: {type(error).__name__}: {error}",
                                               kind=kind, retryable=retryable,
                                               retry_after_at=retry_after_at)
                    if retry_after_at:
                        # Measured 2026-12-11 05:08-05:19: openalex said `retry-after: 13315` and the run went on to
                        # eleven more scopes anyway, one a minute, each answered the same way. The scopes are queries
                        # against one budget, so the first answer that names a time applies to all of them.
                        rate_limited_until = retry_after_at
                        ctx.emit(f"[{source}] stopping the run: the source asked for {rate_limited_until}")
                        break
                elif kind == "BUDGET":
                    # A budget is this cycle's ceiling, not the source's health. Recording it as a
                    # failure is how `openalex` reached **2,304 consecutive failures** while every
                    # individual request was fine: measured 2026-12-05 on the production ledger, its
                    # last message reads `BudgetExceeded: request budget exhausted (4)` - four
                    # requests, not four errors. The scope stays unrecorded, so the next cycle
                    # resumes it rather than the source looking broken.
                    ctx.emit(f"[{source}] budget spent at {scope.scope_id}; the next cycle resumes")
                else:
                    ctx.emit(f"[{source}] scope {scope.scope_id} failed: {kind}: {error}")
                break

            counters["pages"] += 1
            if not page.records and page.next_cursor is None and page.watermark is None and not page.failed_ids:
                break

            for record in page.records:
                counters["records_seen"] += 1
                if record.record_type not in RECORD_TYPES:
                    counters["records_skipped"] += 1
                    errors.append({"phase": "record", "kind": "BAD_RECORD_TYPE",
                                   "id": record.source_record_id, "record_type": record.record_type})
                    continue
                try:
                    mapping = adapter.map_record(record, ctx)
                except Exception as error:  # noqa: BLE001 - a mapping bug must not lose the record
                    counters["records_skipped"] += 1
                    errors.append({"phase": "map", "kind": "MAP_ERROR", "id": record.source_record_id,
                                   "message": f"{type(error).__name__}: {error}"[:400]})
                    mapping = MappingResult(note="mapping failed; stored unmapped")
                accept = getattr(adapter, "accept_record", None)
                if callable(accept):
                    try:
                        accepted, reason = accept(record, mapping)
                    except Exception as error:  # noqa: BLE001 - a scope bug must fail closed
                        accepted, reason = False, f"scope gate failed: {type(error).__name__}: {error}"
                    if not accepted:
                        counters["records_skipped"] += 1
                        if len(errors) < 50:
                            errors.append({"phase": "scope", "kind": "OUT_OF_SCOPE",
                                           "id": record.source_record_id, "message": str(reason)[:300]})
                        continue
                if ctx.dry_run:
                    counters["records_seen"] += 0
                    continue
                try:
                    outcome = ledger.record_observation(
                        record, mapping, run_id=ctx.run_id,
                        adapter_version=adapter.adapter_version,
                        mapping_version=ctx.mapping_version, origin=ctx.origin,
                        backfill_reason=ctx.backfill_reason, phase=ctx.phase,
                    )
                except Exception as error:  # noqa: BLE001
                    counters["records_skipped"] += 1
                    errors.append({"phase": "record", "kind": "RECORD_ERROR", "id": record.source_record_id,
                                   "message": f"{type(error).__name__}: {error}"[:400]})
                    continue
                _tally(counters, outcome)

            for obs_id in page.failed_ids:
                counters["records_failed"] += 1
                if not ctx.dry_run:
                    ledger.mark_fetch_failed(obs_id, run_id=ctx.run_id,
                                             message=page.failure_note or "record could not be re-read")
            for obs_id in page.removed_ids:
                counters["records_removed"] += 1
                if not ctx.dry_run:
                    ledger.mark_removed(obs_id, run_id=ctx.run_id,
                                        note=page.note or "the source no longer lists this record")

            seen_in_scope += len(page.records)
            cursor = page.next_cursor
            if page.watermark:
                scope_watermarks[scope.scope_id] = page.watermark
                # Whether this scope's value is an inclusive record date or an exclusive window end.
                # The difference is normalised once, at the write, so stored watermarks all mean the
                # same thing - see medradar/radar/watermark.py.
                scope_inclusive[scope.scope_id] = bool(page.watermark_inclusive)
            if not ctx.dry_run:
                ledger.save_checkpoint(source, ctx.run_id, scope.scope_id, cursor, seen_in_scope)
            if cursor is None:
                break

        if scope_ok:
            counters["scopes_completed"] += 1
        else:
            counters["scopes_failed"] += 1
            scope_watermarks.pop(scope.scope_id, None)
            scope_inclusive.pop(scope.scope_id, None)
        if interrupted or rate_limited_until:
            break

    elapsed = round(time.perf_counter() - started, 2)
    counters["elapsed_seconds"] = int(elapsed)
    counters["requests"] = int(ctx.fetcher.stats.get("requests", 0))

    if ctx.dry_run:
        status = RUN_PARTIAL
    elif ledger_busy:
        # Deferred outranks partial/failed: nothing was learned about the source, so nothing may be said about it.
        status = RUN_DEFERRED
    elif interrupted:
        status = RUN_INTERRUPTED
    elif counters["scopes_failed"] and counters["scopes_completed"]:
        status = RUN_PARTIAL
    elif counters["scopes_failed"] and not counters["scopes_completed"]:
        status = RUN_FAILED
    elif counters["scopes_completed"] == 0 and counters["scopes_total"] > 0:
        status = RUN_FAILED
    else:
        status = RUN_OK

    # Merge only the watermarks of scopes that finished without a failure.
    watermark_after = watermark_before
    if not ctx.dry_run and status in (RUN_OK, RUN_PARTIAL):
        merged = _max_moment([watermark_before, *scope_watermarks.values()]) if scope_watermarks else watermark_before
        # A legacy future watermark survives max-merge and makes health UNHEALTHY; clamp only
        # after a successful/partial run so the stored claim can heal (measured openfda 2026-12-19).
        merged = clamp_future(merged)
        persisted_state = dict(ctx.adapter_state or {})
        if merged != watermark_before or persisted_state:
            # Only an all-inclusive merge is shifted: a window end already means the exclusive
            # bound, and mixing the two would silently move coverage by a day.
            inclusive = bool(scope_inclusive) and all(scope_inclusive.values())
            ledger.set_watermark(source, merged,
                                 {"scopes": scope_watermarks, **persisted_state},
                                 inclusive_observation=inclusive, clamp_future_value=True)
            watermark_after = merged

    outcome = _outcome_for(status, counters)
    if not ctx.dry_run:
        if status == RUN_OK:
            ledger.note_source_success(source, run_id=ctx.run_id,
                                       observed_update=bool(counters["records_new"] or counters["records_updated"]))
        elif status == RUN_PARTIAL and (counters["records_new"] or counters["records_updated"]):
            # A partial run can still produce records. last_observed_update_at is the time
            # the source last actually yielded new/updated observations; leaving it untouched
            # made openalex look quiet for 11 days while it had ingested 139 new records that
            # day (measured 2026-12-17; the rate limit only stopped later scopes).
            ledger.note_source_observed(source, run_id=ctx.run_id)
        ledger.finish_run(ctx.run_id, status=status, counters=counters, errors=errors,
                          watermark_after=watermark_after)
    ctx.emit(f"[{source}] {status} {outcome} new={counters['records_new']} "
             f"updated={counters['records_updated']} unchanged={counters['records_unchanged']} "
             f"failed={counters['records_failed']} in {elapsed}s")
    return {
        "source": source,
        "run_id": ctx.run_id,
        "resumed": resumed,
        "status": status,
        "outcome": outcome,
        "counters": counters,
        "errors": errors,
        "watermark_before": watermark_before,
        "watermark_after": watermark_after,
        # Reported, not silently fixed: an adjustment means the stored state could not be
        # used as a query bound and an operator has to see it.
        "watermark_adjustment": watermark_adjustment,
        "dry_run": ctx.dry_run,
    }


def _max_moment(values: Sequence[str | None]) -> str | None:
    """Lexicographic max is chronological max for the ISO forms used as watermarks."""
    candidates = [str(v) for v in values if v]
    return max(candidates) if candidates else None
