"""The intelligence pipeline: ingest -> deduplicate -> classify -> resolve -> link -> publish.

Each stage has a different job and a different failure mode, and the separation is what keeps
the system honest:

``ingest``
    Run the source adapters. A source failure is a source failure: it never stops the other
    sources and it never invents an empty result.

``deduplicate``
    Identity is ``(source, source_record_id)`` plus a content hash. The same DOI observed
    through PubMed and through Crossref is *not* a duplicate - it is two independent
    observations that the graph may join with ``OFFICIAL_IDENTIFIER_MATCH``. Deduplication
    never merges two sources into one row; it only prevents the same source row from being
    recorded twice.

``classify``
    The rule layer attaches organisation / product / technology candidates with their method
    and confirmation level. No model runs here.

``resolve``
    Organisation strings resolve through the committed alias table. Below the configured
    confidence the candidate is kept with its score but forms no confirmed edge.

``link``
    Assertions are written to the bitemporal graph, each with its evidence id and rule
    version. Only here does a candidate become an edge, and never above the level its
    evidence supports.

``publish``
    A record becomes visible in the feed and the graph. Nothing is deleted: a removal is a
    state, and a failed fetch is a state.

The pipeline is deliberately restartable at any point. ``advance`` can be run as often as you
like; it picks up whatever is not yet processed, and running it twice changes nothing.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Iterable, Mapping, Sequence

from .adapter import CollectContext, run_source
from .classify import RuleMapper
from .graph import GRAPH_VERSION, TechnologyGraph
from .http import PoliteFetcher
from .ledger import ObservationLedger
from .relevance import ADMISSION_VERSION, classify_observation, now_iso, rules_digest
from .records import (
    MAPPING_VERSION,
    ORIGIN_BACKFILLED,
    ORIGIN_LIVE,
    PHASE_BACKFILL,
    PROC_AI_PENDING,
    PROC_LINKED,
    PROC_PUBLISHED,
    PROC_RAW,
    RUN_DEFERRED,
    MappingResult,
)
from .taxonomy import Taxonomy


@dataclass
class IngestReport:
    sources: list[dict[str, Any]] = field(default_factory=list)
    started_at: str = ""
    elapsed_seconds: float = 0.0

    @property
    def new_records(self) -> int:
        return sum(int(item.get("counters", {}).get("records_new") or 0) for item in self.sources)

    @property
    def updated_records(self) -> int:
        return sum(int(item.get("counters", {}).get("records_updated") or 0) for item in self.sources)

    @property
    def failed_sources(self) -> list[str]:
        return [item["source"] for item in self.sources
                if item.get("status") in ("FAILED", "PARTIAL", "INTERRUPTED")]

    @property
    def no_change(self) -> bool:
        return all(
            item.get("status") in ("OK", "DEFERRED")
            and not item.get("counters", {}).get("records_new")
            and not item.get("counters", {}).get("records_updated")
            for item in self.sources
        )

    def as_dict(self) -> dict[str, Any]:
        return {
            "started_at": self.started_at,
            "elapsed_seconds": self.elapsed_seconds,
            "sources": self.sources,
            "new_records": self.new_records,
            "updated_records": self.updated_records,
            "failed_sources": self.failed_sources,
            "no_change": self.no_change,
            "statement": _ingest_statement(self),
        }


def _ingest_statement(report: IngestReport) -> str:
    if not report.sources:
        return "no source was run"
    if report.failed_sources and not (report.new_records or report.updated_records):
        return (
            "Every attempted source failed or was deferred. MedRadar did not observe a quiet "
            "period - it has no observation for this cycle."
        )
    if report.new_records or report.updated_records:
        return (
            f"{report.new_records} new and {report.updated_records} updated observation(s) were "
            "recorded from the sources that answered."
        )
    return (
        "Every source that answered reported no change. That is a real result: nothing new was "
        "published to the sources MedRadar monitors in this window."
    )


def _is_ledger_busy(error: BaseException) -> bool:
    """Kept as a name here because the engine is where a lock used to be blamed on the source; one definition
    lives in `ledger.is_ledger_busy`."""
    from .ledger import is_ledger_busy

    return is_ledger_busy(error)


def ingest(
    adapters: Sequence[Any],
    ledger: ObservationLedger,
    taxonomy: Taxonomy,
    *,
    fetcher: PoliteFetcher | None = None,
    trigger: str = "manual",
    limit: int = 0,
    dry_run: bool = False,
    resume: bool = True,
    origin: str = ORIGIN_LIVE,
    backfill_reason: str | None = None,
    log: Any = print,
) -> IngestReport:
    """Run each adapter independently. One failure never stops another source.

    origin/backfill_reason separate a deliberate historical import from live discovery. A
    BACKFILLED observation records why it was imported, and the ledger refuses one without a
    reason; the weekly brief then cannot present an imported history as this week's news.
    """
    started = time.time()
    report = IngestReport(started_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    transport = fetcher or PoliteFetcher()
    for adapter in adapters:
        ctx = CollectContext(
            fetcher=transport,
            ledger=ledger,
            trigger=trigger,
            adapter_version=adapter.adapter_version,
            limit=limit,
            dry_run=dry_run,
            origin=origin,
            backfill_reason=backfill_reason,
            phase=PHASE_BACKFILL if origin == ORIGIN_BACKFILLED else None,
            log=log,
        )
        try:
            result = run_source(adapter, ctx, resume=resume)
        except Exception as error:  # noqa: BLE001 - an adapter crash is contained here
            if _is_ledger_busy(error):
                # Round 738. The source did not fail; we could not write. Recording a failure here would be (a) a
                # claim about a source we never asked, (b) another write, to the database that is already locked -
                # the error path raising the error it handles. Wait, say so, and let the next cycle try.
                result = {
                    "source": adapter.source_id,
                    "status": "DEFERRED",
                    "outcome": "DEFERRED_LEDGER_BUSY",
                    "counters": {},
                    "errors": [{"phase": "adapter", "kind": "LEDGER_BUSY",
                                "message": str(error)[:400]}],
                    "deferred_reason": "the ledger was busy (another writer held the lock); nothing is claimed "
                                       "about this source",
                }
                try:
                    log(f"[{adapter.source_id}] deferred: ledger busy ({error}); no failure recorded")
                except Exception:  # pragma: no cover
                    pass
                report.sources.append(result)
                continue
            ledger.note_source_failure(
                adapter.source_id, run_id=None,
                message=f"adapter crashed: {type(error).__name__}: {error}",
                kind="ADAPTER_CRASH", retryable=True,
            )
            result = {
                "source": adapter.source_id,
                "status": "FAILED",
                "outcome": "FETCH_FAILED",
                "counters": {},
                "errors": [{"phase": "adapter", "kind": "ADAPTER_CRASH", "message": str(error)[:400]}],
            }
            try:
                log(f"[{adapter.source_id}] adapter crashed: {type(error).__name__}: {error}")
            except Exception:  # pragma: no cover
                pass
        report.sources.append(result)
    report.elapsed_seconds = round(time.time() - started, 2)
    return report


def advance(
    ledger: ObservationLedger,
    graph: TechnologyGraph,
    taxonomy: Taxonomy,
    *,
    limit: int = 400,
    enqueue_ai: bool = True,
    max_batches: int = 60,
    deadline_seconds: float | None = None,
    log: Any = print,
) -> dict[str, Any]:
    """Resolve, link and publish whatever is pending. Idempotent.

    Runs in batches so a large first load cannot produce one unbounded transaction. The call
    stops for exactly one measured reason and always says which:

    ``CONVERGED``
        A whole batch did no work, and the backlog count that is taken afterwards is zero.
        Running it again would change nothing.

    ``PARTIAL``
        ``deadline_seconds`` or ``max_batches`` ended the call while work was still pending.
        Everything processed so far is committed and the rest is still queued, so the next call
        continues from there. Nothing is skipped and nothing is called finished.

    ``STALLED``
        A batch did no work yet the backlog is not empty: the queries that select work and the
        loop that consumes it disagree. That is a defect, not a busy system, so it is reported
        once instead of being looped over until the budget runs out.

    Continuation is decided by this batch's own deltas. In particular ``admitted`` is the
    number of admission history rows this call added - not the number of rows offered, and not
    the running total. Testing the running total made ``converged`` unreachable after any
    admission at all: a rule-version bump always burnt the full batch budget and then reported
    that it had not converged even when it had finished.
    """
    started = time.monotonic()
    reclassified = 0
    published = 0
    queued = 0
    admitted = 0
    # Round 715. Decided once per call, not per batch: the model directory does not appear mid-run.
    ai_ready = bool(enqueue_ai) and ai_model_path() is not None
    ai_refused = ""
    if enqueue_ai and not ai_ready:
        ai_refused = ("no local model directory was found. Set MEDRADAR_AI_MODEL to a directory "
                      "containing config.json; nothing was downloaded and nothing was queued.")
    materialized = {"pending": 0, "materialized": 0, "assertions_created": 0,
                    "assertions_duplicate": 0, "errors": []}
    mapper = RuleMapper(taxonomy)
    batches = 0
    stop_reason = "batch_budget_exhausted"
    for _batch in range(max(1, int(max_batches))):
        batches += 1
        batch_work = 0

        pending_mapping = ledger.observations_with_stale_mapping(MAPPING_VERSION, limit=limit)
        for row in pending_mapping:
            observation_id = row["observation_id"]
            record = _rebuild_record(ledger, observation_id, row)
            if record is None:
                ledger.set_processing_state(observation_id, PROC_LINKED)
                continue
            mapping = mapper.map(record)
            ledger.record_observation(
                record, mapping,
                run_id=f"reclassify:{MAPPING_VERSION}",
                adapter_version="classifier",
                mapping_version=MAPPING_VERSION,
            )
            if str(row.get("processing_state") or "") in (PROC_RAW, "CLASSIFIED"):
                ledger.set_processing_state(observation_id, PROC_LINKED)
            # The rule layer changed, so the derived graph projection for this record is stale.
            ledger.invalidate_graph(observation_id)
            reclassified += 1
            batch_work += 1

        step = graph.materialize(ledger, limit=limit, log=log)
        materialized["pending"] += step["pending"]
        materialized["materialized"] += step["materialized"]
        materialized["assertions_created"] += step["assertions_created"]
        materialized["assertions_duplicate"] += step["assertions_duplicate"]
        materialized["errors"].extend(step["errors"])
        del materialized["errors"][20:]
        batch_work += step["materialized"]

        for row in ledger.raw(
            "SELECT observation_id FROM observation WHERE processing_state IN ('RAW','CLASSIFIED','LINKED')"
            " LIMIT ?",
            (int(limit),),
        ):
            ledger.set_processing_state(row["observation_id"], PROC_PUBLISHED)
            published += 1
            batch_work += 1

        # Round 715. **Do not queue work nothing can do.** Without a model these rows sat in PENDING
        # forever, every later advance() re-queued whatever the #405 repair had just cleaned up, and
        # the observation's own state was rewritten to AI_PENDING for a step that never ran. The
        # observation keeps its state and stays visible; only the queue entry is withheld.
        if enqueue_ai and ai_ready:
            for row in ledger.raw(
                "SELECT observation_id, latest_version_id FROM observation"
                " WHERE processing_state='PUBLISHED' AND observation_status='ACTIVE' LIMIT ?",
                (int(limit),),
            ):
                ledger.enqueue_task(row["observation_id"], version_id=row["latest_version_id"],
                                    kind="ai_enrichment")
                ledger.set_processing_state(row["observation_id"], PROC_AI_PENDING)
                queued += 1
                batch_work += 1

        batch_admitted = apply_admissions(ledger, limit=limit)
        admitted += batch_admitted
        batch_work += batch_admitted

        if batch_work == 0:
            stop_reason = "converged"
            break
        if deadline_seconds is not None and (time.monotonic() - started) >= float(deadline_seconds):
            stop_reason = "deadline_exceeded"
            break

    backlog = pipeline_backlog(ledger, enqueue_ai=enqueue_ai)
    converged = stop_reason == "converged" and backlog["total"] == 0
    if converged:
        status = "CONVERGED"
    elif stop_reason == "converged":
        # A batch found nothing to do while the measured backlog is non-empty.
        status = "STALLED"
        stop_reason = "stalled"
    else:
        status = "PARTIAL"
    elapsed = round(time.monotonic() - started, 3)
    if not converged:
        try:
            log(f"[advance] {status} after {batches} batch(es) in {elapsed}s (stop_reason="
                f"{stop_reason}): mapping={backlog['mapping']} publish={backlog['publish']}"
                f" ai_queue={backlog['ai_queue']} admission={backlog['admission']}."
                " The remaining work is committed as pending and the next advance() continues it.")
        except Exception:  # pragma: no cover - logging must never fail the pipeline
            pass
    # Round 603. **The graph stage collected twenty real error strings on every cycle and printed none of them.**
    #
    # Measured 2026-12-10 07:34 on production, every cycle:
    #
    #     [graph] materialized 0 observation(s): 0 new assertion(s), 0 duplicate(s), 400 error(s)
    #
    # `graph.materialize()` catches per-record exceptions and keeps up to 20 of them in `errors` — it does keep the
    # text, `f"{type(error).__name__}: {error}"[:400]` — then logs only `len(errors)`. `engine.advance()` extends
    # them into `materialized["errors"]` and truncates back to 20, and returns them, and `scheduler` stores the whole
    # dict in `runtime_state.last_cycle`. So the reasons were being written to the database, truncated, and never
    # shown: a count of 400 with no way to learn what any of them was.
    #
    # That is the same shape as the nightly's swallowed exits (rounds 592-594): a number that is about the wrong
    # subject, because the subject happened to be discarded. The graph stage is what turns observations into
    # product-level assertions, so its failures are exactly the ones this project cannot afford to keep quiet.
    if materialized.get("errors"):
        errors = materialized["errors"]
        for entry in errors[:3]:
            try:
                log(f"[graph] error on {entry.get('observation_id')}: {entry.get('error')}")
            except Exception:  # pragma: no cover - logging must never fail the pipeline
                break
        if len(errors) > 3:
            try:
                log(f"[graph] ... {len(errors) - 3} more error(s) not printed here; "
                    f"the full list is in runtime_state.last_cycle.advanced.graph.errors")
            except Exception:  # pragma: no cover
                pass
    return {
        "reclassified": reclassified,
        "graph": materialized,
        "published": published,
        "ai_queued": queued,
        "ai_ready": ai_ready,
        "ai_refused": ai_refused,
        "admitted": admitted,
        "batches": batches,
        "converged": converged,
        "status": status,
        "stop_reason": stop_reason,
        "elapsed_seconds": elapsed,
        "backlog": backlog,
    }


def ai_model_path() -> str | None:
    """The local model directory this host could load, or ``None``.

    Round 715. **The enqueue step never asked whether a model existed, and that is what made the
    backlog invalid.**

    Measured 2026-12-10 on production (1.24 GB ``radar.db``)::

        runtime_state.ai_state = {"state": "unavailable",
            "reason": "no local model directory was found. Set MEDRADAR_AI_MODEL ...",
            "queue": {"backlog": 74144, "by_state": {"DEFERRED": 10, "PENDING": 74134, "SKIPPED": 8227}}}

    The worker knew all along - it claims tasks, finds no model, and defers them. The enqueue side
    did not ask, so every ``advance()`` refilled the queue with work that could never run, and
    ``pipeline_backlog.ai_queue`` reported 81,991 (every published observation) instead of the 10 rows
    actually queued. PR #405 repaired the data once; the code path that rebuilds it was reverted.

    This never downloads anything: ``default_model_path()`` only looks for a ``config.json`` in the
    usual places and returns None when there is none.
    """
    try:
        from .ai.worker import default_model_path

        found = default_model_path()
        return str(found) if found else None
    except Exception:  # noqa: BLE001 - a missing model is a state, not a crash
        return None


def pipeline_backlog(ledger: ObservationLedger, *, enqueue_ai: bool = True) -> dict[str, int]:
    """Count what ``advance`` still owes, so termination is measured instead of assumed.

    Read-only. ``ai_queue`` only counts towards ``total`` when the caller asked for AI queueing,
    because otherwise that step is deliberately not run and the rows are not outstanding work.
    The graph backlog lives in the separate graph database and is driven by the same batch loop,
    so a zero here means the ledger side is empty, not that every assertion is written.
    """
    mapping = int(ledger.con.execute(
        "SELECT COUNT(*) FROM observation o WHERE COALESCE((SELECT m.mapping_version"
        " FROM observation_mapping m WHERE m.observation_id = o.observation_id"
        " ORDER BY m.mapped_at DESC LIMIT 1), '') <> ?",
        (str(MAPPING_VERSION),),
    ).fetchone()[0])
    publish = int(ledger.con.execute(
        "SELECT COUNT(*) FROM observation WHERE processing_state IN ('RAW','CLASSIFIED','LINKED')"
    ).fetchone()[0])
    # Round 715. **This counted the whole published corpus and called it a queue.**
    #
    # `observation.processing_state='PUBLISHED'` is where every record rests after publishing; it is not
    # a pending-AI marker. Measured 2026-12-10: the queue held 10 rows and this returned 81,991, so
    # `converged = ... and backlog["total"] == 0` could never be true with `enqueue_ai=True`.
    # The queue is the queue: PENDING plus DEFERRED rows in `processing_queue`.
    ai_queue = int(ledger.queue_summary().get("backlog") or 0)
    admission = ledger.admission_backlog(ADMISSION_VERSION, rules_digest=rules_digest())
    return {
        "mapping": mapping,
        "publish": publish,
        "ai_queue": ai_queue,
        "admission": admission,
        # With no model the queued rows are not work this host owes: counting them made every
        # advance() report PARTIAL forever and hid the fact that discovery had finished.
        "total": mapping + publish + admission + (
            ai_queue if (enqueue_ai and ai_model_path() is not None) else 0),
        "ai_ready": ai_model_path() is not None,
    }


def apply_admissions(ledger: ObservationLedger, *, limit: int = 500) -> int:
    """Qualify observations that have no decision for the current admission version.

    The decision is a separate append-only projection: the observation, its versions and its
    first-observed time are untouched, and a rejected record stays in the ledger with a reason.
    """
    rules = rules_digest()
    pending = ledger.admission_pending(ADMISSION_VERSION, limit=limit, rules_digest=rules)
    if not pending:
        return 0
    decided_at = now_iso()
    rows: list[dict[str, Any]] = []
    for row in pending:
        decision = classify_observation(
            {
                "record_type": row.get("record_type"),
                "title": row.get("title"),
                "payload": row.get("payload"),
                "published_at": row.get("published_at"),
                "published_at_precision": row.get("published_at_precision"),
                "event_at": row.get("event_at"),
                "event_at_precision": row.get("event_at_precision"),
            },
            mapped_topics=row.get("mapped_topics"),
            mapped_products=row.get("mapped_products"),
        )
        rows.append({
            "observation_id": row["observation_id"],
            "admission_version": ADMISSION_VERSION,
            "tier": decision.tier,
            "category": decision.category,
            "score": decision.score,
            "reasons": json.dumps(decision.reasons, ensure_ascii=False),
            "features": json.dumps(decision.features, ensure_ascii=False),
            "decision": decision.decision,
            "dimensions": json.dumps(decision.dimensions, ensure_ascii=False, sort_keys=True),
            "rules_digest": rules,
            "evidence_key": _evidence_key(row, rules),
            "judged_version_id": row.get("latest_version_id"),
            "decided_at": decided_at,
        })
    return ledger.record_admissions(rows)


def _evidence_key(row: Mapping[str, Any], rules: str) -> str:
    """Digest of what was judged (the version) and the rules that judged it.

    A re-run with the same evidence and the same rules is a no-op. A different version of the
    record, a different mapping or a different rule digest is a new judgement, appended next to
    the previous one instead of replacing it.
    """
    material = "|".join((
        str(row.get("latest_version_id") or ""),
        ",".join(sorted(str(value) for value in (row.get("mapped_topics") or []))),
        ",".join(sorted(str(value) for value in (row.get("mapped_products") or []))),
        rules,
    ))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:32]


def _rebuild_record(ledger: ObservationLedger, observation_id: str,
                    row: Mapping[str, Any]) -> Any:
    """Reconstruct the RawRecord for a re-classification from its stored version payload."""
    versions = ledger.versions(observation_id)
    if not versions:
        return None
    head = ledger.observation_row(observation_id) or {}
    payload = versions[-1]["payload"] or {}
    from .records import RawRecord

    kind = str(head.get("record_type") or "")
    extra: dict[str, Any] = {"official_identifier": head.get("official_identifier")}
    source = str(head.get("source") or "")
    if source == "openfda_device":
        extra.update({
            "organization_hint": payload.get("applicant"),
            "organization_role": "regulatory_applicant",
            "product_codes": [payload.get("product_code")] if payload.get("product_code") else [],
            "product_hint": payload.get("device_name") or payload.get("trade_name"),
            "product_identifier": head.get("official_identifier"),
        })
    elif source in ("openfda_recall", "openfda_enforcement"):
        from .recall import RECALL_EVENT_IDENTIFIER, RECALL_PRODUCT_IDENTIFIER

        event_id = str(payload.get("res_event_number") or payload.get("event_id") or "").strip()
        identifiers = [(RECALL_PRODUCT_IDENTIFIER, str(head.get("official_identifier") or ""))]
        if event_id:
            identifiers.append((RECALL_EVENT_IDENTIFIER, event_id))
        extra.update({
            "organization_hint": payload.get("recalling_firm"),
            "organization_role": "regulatory_applicant",
            "product_codes": [payload.get("product_code")] if payload.get("product_code") else [],
            "product_hint": payload.get("product_description"),
            "product_identifier": head.get("official_identifier"),
            "identifiers": identifiers,
        })
    elif source in ("pubmed", "crossref"):
        affiliations = list(payload.get("affiliations") or [])
        extra.update({
            "organization_hint": _vendor(affiliations),
            "organization_role": "publication_affiliation",
            "affiliations": affiliations,
            "product_codes": [],
            "doi": payload.get("doi"),
        })
    elif source in ("philips_official", "draeger_official"):
        from .classify import extract_vendor_product

        extra.update({
            "organization_hint": payload.get("publisher"),
            "organization_role": "official_publisher",
            "publisher_hint": payload.get("publisher"),
            "product_hint": extract_vendor_product(head.get("title")),
            "product_identifier": head.get("official_identifier"),
            "product_codes": [],
        })
    return RawRecord(
        source=source,
        source_record_id=str(head.get("source_record_id") or ""),
        official_identifier=head.get("official_identifier"),
        record_type=kind,
        title=str(head.get("title") or ""),
        url=head.get("source_url"),
        event_at=head.get("event_at"),
        event_at_precision=str(head.get("event_at_precision") or "unknown"),
        published_at=head.get("published_at"),
        published_at_precision=str(head.get("published_at_precision") or "unknown"),
        source_updated_at=head.get("source_updated_at"),
        source_updated_at_precision=str(head.get("source_updated_at_precision") or "unknown"),
        payload=payload,
        text=" ".join(filter(None, [str(head.get("title") or ""), str(payload.get("abstract") or ""),
                                   str(payload.get("description") or "")])),
        extra=extra,
    )


def _vendor(affiliations: Iterable[str]) -> str | None:
    for affiliation in affiliations:
        lowered = str(affiliation).lower()
        if any(term in lowered for term in ("philips", "ge healthcare", "ge medical systems",
                                            "draeger", "dräger")):
            return str(affiliation)
    return None


def dedupe_report(ledger: ObservationLedger, *, limit: int = 50) -> dict[str, Any]:
    """Report cross-source identity matches without merging the underlying observations."""
    rows = ledger.raw(
        "SELECT official_identifier, COUNT(DISTINCT source) AS sources, COUNT(*) AS n"
        " FROM observation WHERE official_identifier IS NOT NULL"
        " GROUP BY official_identifier HAVING sources > 1 ORDER BY n DESC LIMIT ?",
        (int(limit),),
    )
    total = int(ledger.con.execute(
        "SELECT COUNT(*) FROM (SELECT official_identifier FROM observation"
        " WHERE official_identifier IS NOT NULL GROUP BY official_identifier"
        " HAVING COUNT(DISTINCT source) > 1)"
    ).fetchone()[0])
    return {
        "cross_source_identifiers": total,
        "sample": rows,
        "note": (
            "Two sources publishing the same official identifier are kept as two independent "
            "observations and joined by OFFICIAL_IDENTIFIER_MATCH in the graph. They are never "
            "merged into one row, because the second observation is the corroboration."
        ),
    }


def pipeline_report(ledger: ObservationLedger, graph: TechnologyGraph) -> dict[str, Any]:
    counts = ledger.counts()
    states = {
        row["processing_state"]: int(row["n"])
        for row in ledger.raw("SELECT processing_state, COUNT(*) AS n FROM observation GROUP BY 1")
    }
    queue = ledger.queue_summary()
    try:
        graph_summary = graph.summary()
    except Exception as problem:  # noqa: BLE001
        # 2026-12-14 第 54 轮：graph.summary() 改用 snapshot_cached，冷缓存时抛 SnapshotBuilding。
        # 这份报告不因图谱正在重建而失败 —— graph 块标 pending。
        if type(problem).__name__ != "SnapshotBuilding":
            raise
        graph_summary = None
    return {
        "counts": {
            "observations": counts.observations,
            "versions": counts.versions,
            "change_events": counts.change_events,
            "sources": counts.sources,
        },
        "processing_state": states,
        "queue": queue,
        "graph": ({
            "nodes": graph_summary["nodes"],
            "edges": graph_summary["edges"],
            "edges_by_type": graph_summary["edges_by_type"],
            "confirmations": graph_summary["confirmations"],
            "graph_version": graph_summary["graph_version"],
            "taxonomy_version": graph_summary["taxonomy_version"],
        } if graph_summary is not None else {"pending": True, "reason": "graph snapshot is being rebuilt"}),
        "change_counts": ledger.change_counts(),
        "dedupe": dedupe_report(ledger, limit=5),
        "flow": ["ingest", "deduplicate", "classify", "resolve", "link", "publish"],
        "note": (
            "A record is deduplicated by (source, source_record_id) plus content hash. Cross-source "
            "identity is a graph relation, not a row merge."
        ),
    }
