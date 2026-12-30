"""FastAPI application for the MedRadar workbench.

Thin projection of medradar.product.dataset: routing, query parsing, HTTP semantics and static
file serving. All measurement lives in the dataset / compare / export modules so that the tests
can exercise the same code the API uses.

Run:

    python -m medradar web --port 8787
"""
from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Iterable

from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response

from . import dataset as dataset_module
from . import resources
from . import brief as brief_module
from .compare import build_compare
from .dataset import (
    EVENT_TYPE_ORDER,
    OWNERSHIP_BASES,
    RETIRED_OWNERSHIP_BASES,
    PRODUCT_NAME,
    PRODUCT_VERSION,
    REVIEW_FILTERS,
    Dataset,
    default_data_dir,
    load_dataset,
)
from .attribution import ownership as ownership_module
from .attribution import status as status_module
from medradar.data_pipeline.status_service import changes_feed, data_status
from .export import (
    compare_markdown,
    compare_markdown_filename,
    csv_filename,
    events_csv,
    organization_markdown,
    organization_markdown_filename,
    provenance_header,
)

MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 25


def _utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class DatasetHolder:
    """Serves one validated dataset and activates new snapshots without blocking requests.

    DATA-002 loaded the new snapshot inside whichever request noticed that the active pointer
    changed, holding one global lock for the whole load. Every other request - including
    ``/api/health`` - queued behind it, and with the 1.6 GB dataset partly in swap that is the
    8 s health timeout observed during the recall sync.

    DATA-003 changes the activation contract:

    * a request never waits for a snapshot load; it always receives the currently validated
      dataset (the old one stays valid until the new one is completely loaded);
    * exactly one background thread loads and validates the new snapshot, then swaps a single
      reference; the old dataset is released by the garbage collector;
    * a failed load keeps the previous dataset and is reported as degraded, as before;
    * activation asks the resource guard first. On a host that cannot hold a second copy the
      activation is *deferred*, the old snapshot keeps serving, and the state is visible.

    ``invalidate(wait=True)`` and :meth:`reload_now` remain synchronous for the loopback review
    service, which needs the new ledger to be visible on the very next read.
    """

    #: How often a request may stat the active pointer and ask the review ledger for its
    #: fingerprint. Two stat calls per request are cheap; a SQLite fingerprint per request is not.
    FINGERPRINT_INTERVAL = 2.0
    #: Backoff after a failed activation, so a broken pointer cannot spin the loader.
    RETRY_DELAYS = (30.0, 60.0, 120.0, 300.0)

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = data_dir
        self._dataset: Dataset | None = None
        self._warm_thread: Any = None
        self._error: str | None = None
        self._state_lock = threading.Lock()
        self._load_lock = threading.Lock()
        self.fingerprint_fn: Any = None
        self._fingerprint: Any = None
        self._snapshot_fingerprint: Any = None
        self.review_db: Path | None = None

        self._next_check = 0.0
        self._next_attempt_at = 0.0
        self._attempts = 0
        self._retry_state: Any = None
        self._reload_thread: threading.Thread | None = None
        self._reload_state = "idle"
        self._reload_error: str | None = None
        self._reload_started_at: str | None = None
        self._reload_finished_at: str | None = None
        self._reload_snapshot: str | None = None
        self._pending_snapshot: str | None = None
        self._reload_phase: str | None = None
        self._reload_progress: tuple[int, int] = (0, 0)
        self._reload_started_mono = 0.0
        self._last_guard: dict[str, Any] | None = None
        self._deferral_count = 0
        self.guard_enabled = True
        self.guard_policy = resources.ACTIVATION_GUARD

    # ------------------------------------------------------------------ paths and state
    def _data_root(self) -> Path:
        root = Path(self.data_dir) if self.data_dir else default_data_dir()
        if (root / "snapshot.json").is_file():
            return root.parent
        return root

    def _data_state(self) -> tuple[Any, Any]:
        review = None
        if self.fingerprint_fn is not None:
            try:
                review = self.fingerprint_fn()
            except Exception:
                review = None
        root = self.data_dir or default_data_dir()
        parts = []
        for name in ("active.json", "snapshot.json"):
            candidate = Path(root) / name
            try:
                stat = candidate.stat()
                parts.append((name, stat.st_mtime_ns, stat.st_size))
            except OSError:
                parts.append((name, None, None))
        return tuple(parts), review

    def _pointer_snapshot_id(self) -> str | None:
        """The snapshot id the active pointer names, without loading the dataset."""
        root = Path(self.data_dir) if self.data_dir else default_data_dir()
        pointer = root / "active.json"
        try:
            payload = json.loads(pointer.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        if not isinstance(payload, dict):
            return None
        return str(payload.get("snapshot_id") or "") or None

    def _changed(self, snapshot_fingerprint: Any, fingerprint: Any) -> bool:
        if self._dataset is None:
            return True
        if snapshot_fingerprint != self._snapshot_fingerprint:
            return True
        return self.fingerprint_fn is not None and fingerprint != self._fingerprint

    # ------------------------------------------------------------------ public API
    def get(self) -> Dataset:
        current = self._dataset
        if current is not None:
            # Never loads here: only decides whether a background activation is due.
            self._maybe_reload()
            return current
        return self._load_initial()

    def warm_async(self) -> None:
        """Build the dataset off the request path.

        Measured 2026-12-03: `/api/meta` hung 25+ seconds and the whole service wedged - `_load_initial()` runs `load_dataset()` plus
        `device_index()` **inside the request thread** while holding `_load_lock`, so every other request that needed the dataset queued
        behind it. One synchronous build that long is not a slow endpoint; it is an outage waiting for a second caller.
        """
        if self._warm_thread is not None and self._warm_thread.is_alive():
            return

        def run() -> None:
            try:
                self._load_initial()
            except Exception:  # noqa: BLE001 - the reason stays in self._error for /api/health
                pass

        self._warm_thread = threading.Thread(target=run, name="dataset-warm", daemon=True)
        self._warm_thread.start()

    def loading(self) -> bool:
        """True while the first build is still running."""
        return self._dataset is None

    def _load_initial(self) -> Dataset:
        """Cold start builds once, off the request path (see `warm_async`)."""
        with self._load_lock:
            current = self._dataset
            if current is not None:
                return current
            snapshot_fingerprint, fingerprint = self._data_state()
            try:
                loaded = load_dataset(self.data_dir, review_db=self.review_db)
                # DATA-003 Correction-1: a dataset is only published once its device index is
                # built. Otherwise the first Device Explorer request after the swap could block
                # on a multi-second index build, and /api/devices could serve a dataset whose
                # index was still being constructed.
                loaded.device_index()
            except Exception as error:
                self._error = str(error)
                raise FileNotFoundError(str(error)) from error
            with self._state_lock:
                self._dataset = loaded
                self._error = None
                self._fingerprint = fingerprint
                self._snapshot_fingerprint = snapshot_fingerprint
            return loaded

    def _maybe_reload(self) -> None:
        now = time.monotonic()
        if now < self._next_check:
            return
        self._next_check = now + self.FINGERPRINT_INTERVAL
        thread = self._reload_thread
        if thread is not None and thread.is_alive():
            return
        snapshot_fingerprint, fingerprint = self._data_state()
        if not self._changed(snapshot_fingerprint, fingerprint):
            return
        if self._retry_state is not None and snapshot_fingerprint != self._retry_state:
            # The active pointer moved since the last failed (or deferred) attempt. This is a
            # different snapshot, so the old backoff must not delay it: retry immediately.
            self._attempts = 0
            self._next_attempt_at = 0.0
            self._retry_state = None
        if now < self._next_attempt_at:
            return
        if not self._start_activation(snapshot_fingerprint, fingerprint):
            # A guard deferral is remembered against this pointer state so a *new* snapshot can
            # still be attempted without waiting out the 15 s deferral cadence.
            if self._reload_state == "deferred":
                self._retry_state = snapshot_fingerprint

    def _start_activation(self, snapshot_fingerprint: Any, fingerprint: Any) -> bool:
        with self._state_lock:
            thread = self._reload_thread
            if thread is not None and thread.is_alive():
                return False
            pending = self._pointer_snapshot_id()
            if not self._guard_allows_activation(pending):
                self._retry_state = snapshot_fingerprint
                return False
            self._reload_state = "loading"
            self._reload_error = None
            self._reload_started_at = _utc_now()
            self._reload_started_mono = time.monotonic()
            self._reload_phase = "starting"
            self._reload_progress = (0, 0)
            self._reload_finished_at = None
            self._reload_snapshot = None
            self._pending_snapshot = pending
            thread = threading.Thread(
                target=self._activation_worker,
                args=(snapshot_fingerprint, fingerprint, pending),
                name="medradar-dataset-activation",
                daemon=True,
            )
            self._reload_thread = thread
        thread.start()
        return True

    def _guard_allows_activation(self, pending: str | None) -> bool:
        """Decide, before allocating a second dataset, that the host can hold it."""
        if not self.guard_enabled:
            return True
        root = self._data_root()
        lock_path = root / "pipeline.lock"
        if resources.pipeline_operation_active(lock_path):
            self._mark_deferred(
                ["pipeline_operation_active"],
                guard={"allowed": False, "reasons": ["pipeline_operation_active"]},
            )
            return False
        rss = resources.process_rss_mb()
        # The new copy is the dataset *plus* its device index (Correction-1 builds the index
        # before the swap), so budget one full anonymous RSS, not 95 % of it.
        required = int(rss * 1.0) + 128 if rss else 512
        decision = resources.evaluate_guard(
            self.guard_policy.with_required(required),
            disk_root=root,
        )
        self._last_guard = decision.to_public()
        if not decision.allowed:
            self._mark_deferred(list(decision.reasons), guard=decision.to_public())
            return False
        return True

    def _mark_deferred(self, reasons: list[str], *, guard: dict[str, Any] | None = None) -> None:
        self._reload_state = "deferred"
        self._deferral_count += 1
        self._reload_error = "deferred: " + ", ".join(reasons)
        if guard is not None:
            self._last_guard = guard
        # Retry on the next fingerprint tick (a few seconds); deferral is not a failure, but it
        # must not be silent either: reload_status() exposes every reason.
        self._next_attempt_at = time.monotonic() + 15.0

    def _activation_worker(self, snapshot_fingerprint: Any, fingerprint: Any, pending: str | None) -> None:
        root = self._data_root()
        resources.write_activation(
            root,
            state="loading",
            snapshot_id=pending,
            started_at=self._reload_started_at,
        )

        def progress(phase: str, done: int, total: int) -> None:
            self._reload_phase = phase
            self._reload_progress = (done, total)

        try:
            loaded = load_dataset(self.data_dir, review_db=self.review_db, progress=progress)
            # Publish only a complete dataset: build the device index before the swap. If this
            # fails, the previous dataset keeps serving and the attempt is retried, so
            # /api/devices can never observe a half-ready index.
            self._reload_phase = "indexing"
            self._reload_progress = (0, 0)
            loaded.device_index()
        except Exception as error:
            with self._state_lock:
                self._error = str(error)
                self._reload_state = "failed"
                self._reload_error = str(error)
                self._reload_phase = "failed"
                self._reload_finished_at = _utc_now()
                self._retry_state = snapshot_fingerprint
                self._attempts += 1
                delay = self.RETRY_DELAYS[min(self._attempts - 1, len(self.RETRY_DELAYS) - 1)]
                self._next_attempt_at = time.monotonic() + delay
            resources.write_activation(
                root,
                state="failed",
                snapshot_id=pending,
                started_at=self._reload_started_at,
                finished_at=self._reload_finished_at,
                error=str(error),
            )
            return
        with self._state_lock:
            # The swap is one reference assignment: a request either sees the old dataset or
            # the new one, never a half-loaded object.
            self._dataset = loaded
            self._error = None
            self._fingerprint = fingerprint
            self._snapshot_fingerprint = snapshot_fingerprint
            self._reload_state = "idle"
            self._reload_error = None
            self._reload_finished_at = _utc_now()
            self._reload_snapshot = loaded.snapshot_id
            self._reload_phase = None
            self._pending_snapshot = None
            self._attempts = 0
            self._retry_state = None
            self._deferral_count = 0
        resources.write_activation(
            root,
            state="loaded",
            snapshot_id=loaded.snapshot_id,
            started_at=self._reload_started_at,
            finished_at=self._reload_finished_at,
        )
        self._reload_progress = (0, 0)

    def reload_now(self, *, timeout: float = 300.0) -> bool:
        """Force a synchronous activation. Used by the loopback review service only."""
        thread = self._reload_thread
        if thread is not None and thread.is_alive():
            thread.join(timeout)
            return False if thread.is_alive() else True
        snapshot_fingerprint, fingerprint = self._data_state()
        with self._load_lock:
            loaded = load_dataset(self.data_dir, review_db=self.review_db)
            # Same completeness rule as the background path.
            loaded.device_index()
            with self._state_lock:
                self._dataset = loaded
                self._error = None
                self._fingerprint = fingerprint
                self._snapshot_fingerprint = snapshot_fingerprint
                self._reload_state = "idle"
                self._reload_error = None
                self._reload_finished_at = _utc_now()
                self._reload_snapshot = loaded.snapshot_id
                self._pending_snapshot = None
                self._retry_state = None
                self._attempts = 0
        return True

    def wait_for_reload(self, timeout: float = 60.0) -> bool:
        """Wait for an in-flight activation; returns True when nothing is loading."""
        deadline = time.monotonic() + timeout
        while True:
            thread = self._reload_thread
            if thread is None or not thread.is_alive():
                return True
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            thread.join(min(remaining, 0.5))

    def poll_once(self, *, force: bool = True) -> dict[str, Any]:
        """Check the active pointer immediately instead of waiting for the next request tick.

        Public so an operator tool (or the review CLI) can ask "is there a newer snapshot?"
        without sleeping through the per-request throttle. Activation itself stays asynchronous.
        """
        if force:
            self._next_check = 0.0
        self._maybe_reload()
        return self.reload_status()

    def reload_status(self) -> dict[str, Any]:
        with self._state_lock:
            current = self._dataset
            now = time.monotonic()
            next_attempt = max(0.0, self._next_attempt_at - now) if self._next_attempt_at else 0.0
            elapsed = (
                round(now - self._reload_started_mono, 1)
                if self._reload_state == "loading" and self._reload_started_mono
                else None
            )
            return {
                "state": self._reload_state,
                "phase": self._reload_phase,
                "progress": {"done": self._reload_progress[0], "total": self._reload_progress[1]},
                "elapsed_s": elapsed,
                "active_snapshot": current.snapshot_id if current is not None else None,
                # Correction-1: a published dataset always has its device index built, so this
                # is True whenever a dataset is active. It exists so an operator can prove the
                # data and the index were published together.
                "index_ready": bool(
                    current is not None and getattr(current, "_device_index", None) is not None
                ),
                "pending_snapshot": self._pending_snapshot,
                "started_at": self._reload_started_at,
                "finished_at": self._reload_finished_at,
                "last_activated_snapshot": self._reload_snapshot,
                "attempts": self._attempts,
                "deferrals": self._deferral_count,
                "next_attempt_in_s": round(next_attempt, 1) if next_attempt else 0.0,
                "last_error": self._reload_error,
                "guard": self._last_guard,
                "using_fallback": bool(self._error),
            }

    @property
    def degraded_error(self) -> str | None:
        return self._error

    def invalidate(self, *, wait: bool = False) -> None:
        """Mark the current dataset stale. The old dataset keeps serving until the swap."""
        with self._state_lock:
            self._snapshot_fingerprint = None
            self._fingerprint = None
        self._next_check = 0.0
        self._next_attempt_at = 0.0
        self._retry_state = None
        self._attempts = 0
        if wait:
            self.reload_now()
        else:
            self._maybe_reload()

    def status(self) -> tuple[str, str | None]:
        try:
            self.get()
        except Exception as error:
            return "degraded", str(error)
        if self._error:
            return "degraded", self._error
        return "ok", None


def raise_for_basis(basis: str | None) -> None:
    if not basis:
        return
    if basis in RETIRED_OWNERSHIP_BASES:
        raise HTTPExceptionCompat(
            400,
            "retired_basis",
            "the basis " + basis + " was retired in PRODUCT-003",
            "it excluded predecessor applicant names, which is not the same as restoring the owner at event time; "
            "use " + RETIRED_OWNERSHIP_BASES[basis] + ", which requires a verified relation with an effective date and "
            "reports the excluded unknown records",
        )
    if basis not in OWNERSHIP_BASES:
        raise HTTPExceptionCompat(400, "bad_basis", "basis must be one of " + ", ".join(OWNERSHIP_BASES))


def _error(status_code: int, code: str, message: str, hint: str | None = None) -> JSONResponse:
    body: dict[str, Any] = {"error": {"code": code, "message": message}}
    if hint:
        body["error"]["hint"] = hint
    return JSONResponse(status_code=status_code, content=body)


def _parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _parse_event_types(value: str | None) -> list[str]:
    items = _parse_csv(value)
    invalid = [item for item in items if item not in EVENT_TYPE_ORDER]
    if invalid:
        raise ValueError("unknown event type(s): " + ", ".join(invalid) + "; expected " + ", ".join(EVENT_TYPE_ORDER))
    return items


def _parse_int(value: str | None, name: str, default: int, minimum: int, maximum: int) -> int:
    if value is None or value == "":
        return default
    try:
        parsed = int(value)
    except ValueError as error:
        raise ValueError("invalid integer for " + name) from error
    if parsed < minimum or parsed > maximum:
        raise ValueError(name + " must be between " + str(minimum) + " and " + str(maximum))
    return parsed


def _events_payload(dataset: Dataset, applied: dict[str, str], org_keys: list[str], event_types: list[str],
                    date_from: str | None, date_to: str | None, categories: list[str], query: str | None,
                    review: str | None, basis: str | None, sort: str, page: int, page_size: int,
                    product_code: str | None = None) -> dict[str, Any]:
    filtered = dataset.filter_events(
        org_keys=org_keys or None,
        event_types=event_types or None,
        date_from=date_from,
        date_to=date_to,
        categories=categories or None,
        query=query,
        review=review,
        basis=basis,
        product_code=product_code,
    )
    ordered = dataset.sort_events(filtered, sort)
    total = len(ordered)
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    start = (page - 1) * page_size
    items = ordered[start:start + page_size]
    window = {"from": date_from, "to": date_to}
    return {
        "items": [event.to_public() for event in items],
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": total_pages,
        "applied_filters": applied,
        "aggregations": dataset_module.aggregate(ordered),
        "counts": dataset.counts(ordered),
        "basis": dataset.basis(
            ordered,
            event_types=event_types or list(EVENT_TYPE_ORDER),
            window=window,
            rule="Count of attributed regulatory records matching the filters; "
            + (
                "current-group attribution (records filed by an acquired predecessor are counted under the current group; owner at event time is reported per record)"
                if basis != "historical_owner_verified"
                else "historical-owner basis (only records where a verified relation with an effective date places control with this group at the event date)"
            ),
        ),
        "ownership_basis": basis or "current_group",
        "review_filter": review or "any",
        "snapshot": dataset.snapshot_ref(),
    }


def create_app(
    data_dir: Path | str | None = None,
    setup=None,
    pipeline_db: Path | str | None = None,
    radar_dir: Path | str | None = None,
) -> FastAPI:
    """Build the read-only public application.

    setup(app) is invoked after the API routes and before the SPA static routes are registered.
    The internal review service uses it to mount write routes on its own application; the public
    application is this function without setup, so it contains no write route at all.
    """
    holder = DatasetHolder(Path(data_dir) if data_dir else None)
    # Resolve once: a release tree is deployed behind a symlink, and the SPA handler compares
    # the served file's real parents against this directory. An unresolved symlink path made the
    # containment check fail, so every asset request fell through to index.html and the app
    # rendered nothing (production symptom: text/html for a .js URL).

    # LAUNCH-001: a published deployment does not serve the interactive API schema. The public
    # alpha gate would 404 those paths anyway; not generating them removes the surface entirely.
    _public_alpha = os.environ.get("MEDRADAR_PUBLIC_ALPHA") == "1"
    app = FastAPI(
        title="MedRadar workbench API",
        version=PRODUCT_VERSION,
        description="Medical technology intelligence over an immutable openFDA snapshot.",
        docs_url=None if _public_alpha else "/api/docs",
        redoc_url=None,
        openapi_url=None if _public_alpha else "/openapi.json",
    )
    # Compress text responses. Measured 2026-11-30 with the same 344 KB export: 0.31 s on loopback, **0.85 s through the
    # Cloudflare relay, 57.7 s through the localhost.run relay** - the China-reachable path is ~5 KB/s, so the size of a
    # response decides whether that entry is usable at all. Export bodies are repetitive CSV/JSON and shrink ~4x.
    from starlette.middleware.gzip import GZipMiddleware

    app.add_middleware(GZipMiddleware, minimum_size=1024)

    # Hardening round 3 (H-12): exports are CPU-heavy and were being piled up by a crawler - one queue turned a 7-second
    # export into a 90-second timeout and a 502 for every reader. This sits as a Starlette middleware (not a wrapper
    # around the returned app) so the object stays a FastAPI app: routes, `user_middleware` and TestClient keep working.
    # It only ever looks at /download; pages, /api and /healthz pass straight through.
    from ..radar.export_budget import ExportBudget

    app.add_middleware(ExportBudget)
    # Round96: /paper is synchronous and may wait on outbound enrichment. Keep
    # its admitted requests from occupying every AnyIO blocking-thread token;
    # excess paper lookups are refused on the event loop before sync dispatch.
    # Other pages, including synchronous /ops, bypass this gate.
    from .paper_lookup_budget import PaperLookupBudget, configured_paper_lookup_limit

    app.add_middleware(PaperLookupBudget, limit=configured_paper_lookup_limit())
    # Round 163: distributed source addresses can each stay under the per-client scan budget
    # and still occupy every blocking token with synchronous /device scans. Cap admitted scans
    # per worker on the event loop; /healthz, exports and unrelated pages pass straight through.
    from .device_scan_budget import DeviceScanBudget, configured_device_scan_limit

    app.add_middleware(DeviceScanBudget, limit=configured_device_scan_limit())
    app.state.holder = holder
    # Round 449. **The masthead cache started empty, so it helped the second reader and not the first.**
    #
    # Round 445 measured the deploy-time first request at 0.645 s and I took that as fixed; re-measured 2026-12-08
    # across two restarts it is **6.81 s**, then 0.007 s. The earlier reading was a cache already filled by an earlier
    # request in the same process - the first reader after every restart still paid for
    # `COUNT(DISTINCT paper_id) FROM paper_term` (2.07 s) and the rest.
    #
    # So the cache is filled **before** anyone arrives: a daemon thread waits for the start-up work to settle, opens
    # the store the same way a request would, and calls `_counts` once. A failure here is silent on purpose - `_counts`
    # caches only clean readings, so a warm-up that cannot read leaves the cache empty and the first request behaves
    # exactly as it does today.
    try:
        import threading as _threading_warm

        def _warm_masthead() -> None:
            # Round 450b. **Two seconds, not eight.** The eight was borrowed from `dataset-warm-delay`, which loads a
            # 1-2 GB dataset and must not compete with the first render. This one runs five COUNTs, and measured
            # 2026-12-08 the heaviest is **0.119 s** once pages are warm - the warm-up's own read is what warms them.
            # Waiting eight seconds meant the deploy's own latency probe, and any reader in that window, still paid
            # the **4.8 s** cold cost.
            time.sleep(2.0)
            try:
                from ..radar import pages as _pages

                store = _pages._store_for_warmup() if hasattr(_pages, "_store_for_warmup") else None
                if store is not None:
                    _pages._counts_for_warmup(store)
            except Exception:  # noqa: BLE001 - a cold cache is the status quo, not a failure
                pass

        _threading_warm.Thread(target=_warm_masthead, name="masthead-warm", daemon=True).start()
    except Exception:  # noqa: BLE001 - never stop the app from starting
        pass
    # Round 199 (program M1): start the build now, in the background, so the first request after a restart answers 503 「warming」 instead of
    # blocking for tens of seconds. `dataset()` calls this again if it is somehow not running, so a failed warm-up self-heals on the next hit.
    try:
        # Round 2 of the programme: started immediately, this build competes with the first page render on a 2-vCPU box (measured: the first
        # /ops waited 30 s while the warm-up ran). Five seconds is enough for a first request to be served from a quiet CPU.
        import threading as _threading

        #: Round 428. **A fixed five-second delay assumes the box is calm five seconds after a restart. Measured
        #: 2026-12-08 05:40 it was not**: the warm-up's own reads put the machine at 86 % iowait, every page then
        #: answered `000 · 40 s`, and the watchdog declined to restart it because `load1 > 3.0` reads as "contention,
        #: not a wedge" - so the site stayed down until a human restarted it.
        #:
        #: One thread was measured doing the work: `tid 1125934`, **411 MB in 20 s**, holding ten descriptors on the
        #: 3.5 GB reference store plus the 23 MB `events.jsonl.gz`. Ten GB over five minutes. On this 2-vCPU box with
        #: a 3.5 GB store and 0.6 % of it resident, that is a self-inflicted outage, not a warm-up.
        #:
        #: So the delay is now a **gate**: wait for load to fall below `_WARM_MAX_LOAD` before starting, and give up
        #: rather than pile on when it never does. Giving up is safe - `dataset()` calls `warm_async()` on the next
        #: request, so the load still happens, just not while the box is already saturated.
        _WARM_MAX_LOAD = 2.0
        _WARM_GATE_SECONDS = 600.0
        _WARM_POLL_SECONDS = 10.0

        def _load1() -> float:
            try:
                return float(Path("/proc/loadavg").read_text(encoding="ascii").split()[0])
            except Exception:  # noqa: BLE001 - no procfs means no gate, and the delay below still applies
                return 0.0

        def _delayed_warm() -> None:
            # Round 560. **`MEDRADAR_INPROCESS_WARMUP=0` only turned off half the warm-up, and the other half was
            # 318 MB.**
            #
            # Measured 2026-12-09 on the production unit, which sets that variable and also runs an external
            # `medradar-warm.service`. RSS once per second from the moment `main()` starts:
            #
            #     t+ 2s   54 MB    t+16s   77 MB    t+24s  237 MB
            #     t+14s   54 MB    t+20s  148 MB    t+32s  372 MB   <- stops
            #     t+40s  372 MB
            #
            # Flat for fourteen seconds, then a 318 MB climb in eighteen. Fourteen seconds is `time.sleep(5.0)` below
            # plus the load-gate polling; the climb is `warm_async()` building the whole workbench dataset. On this box
            # the workbench is a footnote — the reader-facing pages are radar pages — so the service paid 318 MB of a
            # 448 MB `MemoryHigh` for a code path its traffic rarely touches.
            #
            # The variable's name says "in-process warm-up", so it now covers both paths: the `_warm` thread below
            # (radar pages) and this one (workbench dataset). Giving up here is safe by design — `dataset()` calls
            # `warm_async()` itself when a request needs the data, so the build still happens, just when someone
            # wants it, and the first such request pays what every request would otherwise have paid at boot.
            if os.environ.get("MEDRADAR_INPROCESS_WARMUP", "1").strip().lower() in ("0", "off", "no", "false"):
                return
            time.sleep(5.0)
            waited = 0.0
            while waited < _WARM_GATE_SECONDS:
                if _load1() <= _WARM_MAX_LOAD:
                    break
                time.sleep(_WARM_POLL_SECONDS)
                waited += _WARM_POLL_SECONDS
            else:
                # The box never calmed down. Leave the build to the first real request rather than add to the pile.
                return
            try:
                holder.warm_async()
            except Exception:  # noqa: BLE001 - a failed warm-up self-heals on the next dataset() call
                pass

        _threading.Thread(target=_delayed_warm, name="dataset-warm-delay", daemon=True).start()
    except Exception:  # noqa: BLE001 - a broken warm-up must not stop the app from starting
        pass
    app.state.pipeline_db = Path(pipeline_db) if pipeline_db is not None else None

    #: Round 23: the endpoints whose handler answers with a full scan. Measured 2026-12-04: `/device?query=DCTclock` runs
    #: `version_or_model LIKE '%DCTclock%'` -> `SCAN udi_device USING COVERING INDEX idx_udi_model_nocase`, **1.3-1.8 s of CPU** over 5,258,159
    #: entries. A reader typing one query never notices; two scrapers sending 42% of all requests made the whole site slow and every latency
    #: probe came back `busy`. The budget is per client and generous (12 in a burst, one every 20 s after that).
    # `/device?q=` is the canonical alias used by the page's own links. Both spellings are
    # matched in is_scanning_request(); matching only `query` here let the alias bypass the budget.

    @app.middleware("http")
    async def timing(request: Request, call_next):  # type: ignore[no-untyped-def]
        from ..radar.expensive import SEARCH_BUDGET, client_key, is_scanning_request

        started = time.perf_counter()
        # Round 106: the checker must see a **fresh** render, not a cached one. Scoped to this request via a contextvar, so normal readers
        # keep the cache and the checker compares page-against-database rather than cache-age-against-database.
        from ..radar.cache_switch import CACHE_BYPASS

        # Round 107b: `x-medradar-selfcheck` means "do not throttle me" and is sent by every self-check request. Using it to bypass the page cache
        # made `pages warm` impossible to satisfy - that check measures whether the second read of a page is faster than the first, and with the
        # bypass on for all of its own requests no page ever became warm (measured: ops 5.39 s vs 5.73 s, i.e. no warming at all). Freshness is a
        # different intent, so it gets its own header, sent only by `basis_check`.
        bypass = CACHE_BYPASS.set(bool(request.headers.get("x-medradar-fresh")))
        path = request.url.path
        if is_scanning_request(path, request.query_params):
            # Round 39: a request that says it is the operator's own checker is not budgeted - selfcheck was getting 429 from the site it was
            # checking, which turns "the site answers" into a false failure inside the report meant to catch failures.
            key = client_key(request.client.host if request.client else None,
                             request.headers.get("x-forwarded-for"),
                             selfcheck=request.headers.get("x-medradar-selfcheck"))
            allowed, retry_after = SEARCH_BUDGET.take(key) if key is not None else (True, 0.0)
            if not allowed:
                from fastapi.responses import PlainTextResponse

                return PlainTextResponse(
                    "这个客户端在对同一台服务器连续发起需要全库扫描的检索。\n"
                    f"请 {int(retry_after) + 1} 秒后再试；正常阅读（每次一问、翻页、点开详情）不会触发这个上限。\n",
                    status_code=429,
                    headers={"Retry-After": str(int(retry_after) + 1)},
                )
        try:
            response = await call_next(request)
        finally:
            # 复位，避免同一个 worker 里的下一个请求继承旁路
            CACHE_BYPASS.reset(bypass)
        response.headers["X-Response-Time-ms"] = format((time.perf_counter() - started) * 1000.0, ".1f")
        return response

    def dataset() -> Dataset:
        # Round 199 (program M1): a request must never wait on the cold build. While the background warm-up runs, answer 503 with a
        # Retry-After - that is a bounded, truthful answer, and it keeps the event loop free.
        if holder.loading():
            holder.warm_async()
            raise HTTPExceptionCompat(
                503, "dataset_warming",
                "The dataset is still being built in the background; retry in a few seconds.",
                "no action needed - this is the first request after a restart")
        try:
            return holder.get()
        except FileNotFoundError as error:
            raise HTTPExceptionCompat(503, "dataset_unavailable", str(error), "collect the snapshot with: python scripts/product_collect.py")
        except Exception as error:
            raise HTTPExceptionCompat(503, "dataset_error", str(error))

    # ---------------------------------------------------------------- health & meta
    def _health_payload() -> tuple[int, dict[str, Any]]:
        data = None
        dataset_error = holder.degraded_error
        try:
            data = holder.get()
        except Exception as error:
            dataset_error = str(error)
        try:
            status_payload = data_status(
                data_dir=holder.data_dir or dataset_module.default_data_dir(),
                pipeline_db=app.state.pipeline_db,
            )
        except Exception as error:
            status_payload = {
                "health": {
                    "data": {"state": "unknown"},
                    "sync": {"state": "unknown", "error": str(error)},
                    "freshness": {"state": "unknown", "error": str(error)},
                }
            }
        pipeline_health = status_payload.get("health") or {}
        if pipeline_health.get("data") is not None:
            pipeline_health["data"]["using_fallback"] = bool(holder.degraded_error)
        activation = holder.reload_status()
        activation_state = str(activation.get("state") or "idle")
        if activation_state in ("deferred", "failed"):
            activation_health = "degraded"
        elif activation_state == "loading":
            activation_health = "loading"
        else:
            activation_health = "ok"
        data_state = "available" if data is not None else "unavailable"
        if holder.degraded_error:
            data_state = "degraded"
        checks = {
            "liveness": {"state": "ok", "detail": "the web process answered"},
            "readiness": {
                "state": "ok" if data is not None else "not_ready",
                "detail": "a validated dataset is loadable" if data is not None else "no validated dataset is loadable",
            },
            "data": {
                "state": data_state,
                "snapshot_id": (data.snapshot_ref().get("id") if data is not None else None),
                "using_fallback": bool(holder.degraded_error),
                "error": dataset_error,
            },
            "activation": {
                "state": activation_health,
                "detail": activation_state,
                "pending_snapshot": activation.get("pending_snapshot"),
                "next_attempt_in_s": activation.get("next_attempt_in_s"),
                "deferrals": activation.get("deferrals"),
                "last_error": activation.get("last_error") if activation_state != "idle" else None,
                "guard_reasons": (activation.get("guard") or {}).get("reasons") if activation.get("guard") else None,
            },
            "sync": pipeline_health.get("sync") or {"state": "unknown"},
            "freshness": pipeline_health.get("freshness") or {"state": "unknown"},
        }
        states = {str(check.get("state") or "unknown") for check in checks.values()}
        if data is None:
            overall = "not_ready"
        elif states & {"degraded", "not_ready", "failed", "unavailable", "stale"}:
            overall = "degraded"
        elif "unknown" in states:
            overall = "unknown"
        else:
            overall = "ok"
        payload = {
            "status": overall,
            "snapshot": data.snapshot_ref() if data is not None else None,
            "version": PRODUCT_VERSION,
            "store": str(data.data_dir) if data is not None else str(holder.data_dir or dataset_module.default_data_dir()),
            "checks": checks,
            "activation": activation,
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        return (200 if data is not None else 503), payload

    @app.get("/api/livez")
    def livez() -> Any:
        return {"status": "alive", "version": PRODUCT_VERSION}

    @app.get("/api/readyz")
    def readyz() -> Any:
        status_code, payload = _health_payload()
        return JSONResponse(
            status_code=status_code,
            content={
                "ready": payload["status"] != "not_ready",
                "status": payload["status"],
                "snapshot": payload["snapshot"],
                "checks": {"readiness": payload["checks"]["readiness"], "data": payload["checks"]["data"]},
            },
        )

    @app.get("/api/health")
    def health() -> Any:
        status_code, payload = _health_payload()
        return JSONResponse(status_code=status_code, content=payload)

    @app.get("/api/meta")
    def meta() -> Any:
        return dataset().meta()

    # ---------------------------------------------------------------- data lifecycle
    @app.get("/api/data-status")
    def pipeline_status() -> Any:
        try:
            status = data_status(
                data_dir=holder.data_dir or dataset_module.default_data_dir(),
                pipeline_db=app.state.pipeline_db,
            )
        except Exception as error:
            status = {
                "schema": "medradar.data_status.v1",
                "configured": True,
                "state": "error",
                "message": "The pipeline state database could not be read: " + str(error),
                "terminology": {"continuously_monitored": True, "automatically_synchronized": True, "real_time_claim": False, "labels": []},
                "snapshot": None,
                "synchronization": {"state": "error", "last_successful_sync": None, "last_check_attempt": None},
                "sources": [],
                "health": {"data": {"state": "unknown"}, "sync": {"state": "unknown"}, "freshness": {"state": "unknown"}},
                "change_counts": {}, "recent_runs": [], "incidents": [], "change_feed": [],
                "latency": {"official_source_version": None, "last_checked_by_medradar": None,
                            "last_successful_sync": None, "sync_lag_hours": None,
                            "statement": "Pipeline state is unreadable; no synchronization claim is made."},
            }
        try:
            data = dataset()
            status["data_snapshot"] = data.snapshot_ref()
            status["freshness"] = data.freshness()
            status.setdefault("health", {}).setdefault("data", {})["using_fallback"] = bool(holder.degraded_error)
            status["dataset_error"] = holder.degraded_error
        except Exception as error:
            # The lifecycle page must remain usable when the active snapshot is the thing
            # that failed to load. Do not replace it with a 503 and hide the pipeline state.
            status["data_snapshot"] = None
            status["freshness"] = None
            status["dataset_error"] = str(error)
        # DATA-003: a published snapshot can be waiting for activation (loading, or deferred by
        # the resource guard). The page must show that difference instead of a stale "ok".
        status["dataset_activation"] = holder.reload_status()
        return status

    @app.get("/api/changes")
    def changes(
        source: str | None = None,
        type: str | None = None,
        org: str | None = None,
        limit: int = Query(default=50),
        offset: int = Query(default=0),
    ) -> Any:
        allowed_sources = {
            "openfda_510k", "openfda_pma", "openfda_recall", "openfda_classification",
        }
        allowed_types = {
            "ADDED", "UPDATED", "REMOVED_CONFIRMED", "UNCHANGED",
            "MISSING_ON_RECHECK", "UNRESOLVED",
        }
        if source and source not in allowed_sources:
            raise HTTPExceptionCompat(400, "bad_source", "source must be one of " + ", ".join(sorted(allowed_sources)))
        if type and type not in allowed_types:
            raise HTTPExceptionCompat(400, "bad_change_type", "type must be one of " + ", ".join(sorted(allowed_types)))
        if limit < 1 or limit > 200:
            raise HTTPExceptionCompat(400, "bad_limit", "limit must be between 1 and 200")
        if offset < 0:
            raise HTTPExceptionCompat(400, "bad_offset", "offset must be non-negative")
        return changes_feed(
            source_id=source, change_type=type, organization_key=org,
            limit=int(limit), offset=int(offset),
            pipeline_db=app.state.pipeline_db,
            data_dir=holder.data_dir or dataset_module.default_data_dir(),
        )

    # ---------------------------------------------------------------- search
    @app.get("/api/search")
    def search(q: str = Query(default=""), limit: int = Query(default=8)) -> Any:
        if not q.strip():
            raise HTTPExceptionCompat(400, "empty_query", "q is required")
        data = dataset()
        return data.search(q.strip(), max(1, min(int(limit), 20)))

    # ---------------------------------------------------------------- organizations
    @app.get("/api/organizations")
    def organizations() -> Any:
        return dataset().organizations_payload()

    @app.get("/api/organizations/{key}")
    def organization(key: str) -> Any:
        data = dataset()
        if data.organization(key) is None:
            raise HTTPExceptionCompat(404, "organization_not_found", "unknown organization key: " + key)
        return data.organization_profile(key)

    @app.get("/api/organizations/{key}/events")
    def organization_events(key: str, types: str | None = None, date_from: str | None = Query(default=None, alias="from"),
                            date_to: str | None = Query(default=None, alias="to"), category: str | None = None,
                            q: str | None = None, review: str | None = None, basis: str | None = None,
                            product_code: str | None = None,
                            sort: str = "event_date_desc",
                            page: str | None = None, page_size: str | None = None) -> Any:
        data = dataset()
        if data.organization(key) is None:
            raise HTTPExceptionCompat(404, "organization_not_found", "unknown organization key: " + key)
        return _event_response(data, [key], types, date_from, date_to, category, q, review, basis, sort, page, page_size, product_code)

    # ---------------------------------------------------------------- events
    @app.get("/api/events")
    def events(org: str | None = None, types: str | None = None, date_from: str | None = Query(default=None, alias="from"),
               date_to: str | None = Query(default=None, alias="to"), category: str | None = None,
               q: str | None = None, review: str | None = None, basis: str | None = None,
               product_code: str | None = None,
               sort: str = "event_date_desc",
               page: str | None = None, page_size: str | None = None) -> Any:
        data = dataset()
        org_keys = _parse_csv(org)
        unknown = [key for key in org_keys if data.organization(key) is None]
        if unknown:
            raise HTTPExceptionCompat(400, "unknown_organization", "unknown organization key(s): " + ", ".join(unknown))
        return _event_response(data, org_keys, types, date_from, date_to, category, q, review, basis, sort, page, page_size, product_code)

    def _event_response(data: Dataset, org_keys: list[str], types: str | None, date_from: str | None, date_to: str | None,
                        category: str | None, q: str | None, review: str | None, basis: str | None, sort: str,
                        page: str | None, page_size: str | None, product_code: str | None = None) -> Any:
        try:
            event_types = _parse_event_types(types)
            categories = _parse_csv(category)
            page_number = _parse_int(page, "page", 1, 1, 100000)
            size = _parse_int(page_size, "page_size", DEFAULT_PAGE_SIZE, 10, MAX_PAGE_SIZE)
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))
        if sort not in ("event_date_desc", "event_date_asc", "official_id_asc"):
            raise HTTPExceptionCompat(400, "bad_sort", "sort must be one of event_date_desc, event_date_asc, official_id_asc")
        if review and review not in REVIEW_FILTERS:
            raise HTTPExceptionCompat(400, "bad_review", "review must be one of " + ", ".join(REVIEW_FILTERS))
        raise_for_basis(basis)
        applied = {
            "org": ",".join(org_keys),
            "types": ",".join(event_types),
            "from": date_from or "",
            "to": date_to or "",
            "category": ",".join(categories),
            "product_code": product_code or "",
            "q": q or "",
            "review": review or "",
            "basis": basis or "current_group",
            "sort": sort,
        }
        return _events_payload(data, applied, org_keys, event_types, date_from, date_to, categories, q,
                               None if review in (None, "", "any") else review,
                               None if basis in (None, "", "current_group") else basis, sort, page_number, size,
                               product_code)

    @app.get("/api/events/{event_id:path}")
    def event_detail(event_id: str) -> Any:
        data = dataset()
        event = data.resolve_event(event_id)
        if event is None:
            raise HTTPExceptionCompat(404, "event_not_found", "unknown event identifier: " + event_id + " (expected a full event id such as openfda_510k:K231234, or a unique official FDA identifier)")
        source = next((row for row in data.sources() if row["source_id"] == event.source_id), None)
        queried = None
        for entry in data.manifest.get("organizations") or []:
            for query in entry.get("queries") or []:
                if query.get("source_id") == event.source_id and query.get("urls"):
                    queried = query["urls"][0]
                    break
            if queried:
                break
        return {
            "event": event.to_public(),
            "provenance": {
                "source_id": event.source_id,
                "source_name": source["name"] if source else event.source_id,
                "official_url": event.official_url,
                "queried_endpoint": queried,
                "collected_at": data.collected_at,
                "official_identifier_label": {
                    "openfda_510k": "510(k) number",
                    "openfda_pma": "PMA number (and supplement)",
                    "openfda_recall": "FDA recall product reference",
                }.get(event.source_id, "official identifier"),
                "raw": event.raw,
            },
            "freshness": data.freshness(),
        }

    # ---------------------------------------------------------------- device intelligence (PRODUCT-003)
    def _device_payloads():
        from .device import payloads

        return payloads

    @app.get("/api/devices")
    def devices(q: str | None = None, org: str | None = None, product_code: str | None = None,
                category: str | None = None, pathway: str | None = None, relation: str | None = None,
                sort: str = "relevance", page: int = 1, page_size: int = 25) -> Any:
        data = dataset()
        if org and data.organization(org) is None:
            raise HTTPExceptionCompat(400, "unknown_organization", "unknown organization key: " + org)
        if pathway and pathway not in ("510k", "pma"):
            raise HTTPExceptionCompat(400, "bad_pathway", "pathway must be 510k or pma")
        if relation and relation not in ("confirmed", "candidate", "none", "any"):
            raise HTTPExceptionCompat(400, "bad_relation", "relation must be confirmed, candidate, none or any")
        return _device_payloads().explorer(
            data,
            q=q,
            organization=org,
            product_code=product_code,
            category=category,
            pathway=pathway,
            relation=None if relation in (None, "", "any") else relation,
            page=page,
            page_size=page_size,
            sort=sort,
        )

    @app.get("/api/flagship/resolve")
    def flagship_resolve(query: str = Query(..., min_length=1, max_length=200)) -> Any:
        from medradar.radar.flagship_evidence import resolve_flagship
        return resolve_flagship(query)

    @app.get("/api/flagship/products")
    def flagship_products() -> Any:
        from medradar.radar.flagship_evidence import list_products
        products = list_products()
        return {"schema": "medradar.flagship.products.v1", "count": len(products), "products": products}

    @app.get("/api/flagship/audit")
    def flagship_audit() -> Any:
        from medradar.radar.flagship_evidence import audit_flagship
        products = audit_flagship()
        return {"schema": "medradar.flagship.audit.v1", "count": len(products), "products": products}

    @app.get("/api/devices/quality")
    def devices_quality() -> Any:
        data = dataset()
        from .device import quality_report

        payload = quality_report(data.device_index())
        payload["index_build_ms"] = round(data.device_index_build_ms or 0.0, 1)
        payload["snapshot"] = data.snapshot_ref()
        return payload

    @app.get("/api/devices/unlinked")
    def devices_unlinked(page: int = 1, page_size: int = 25) -> Any:
        return _device_payloads().unlinked_recalls(dataset(), page=page, page_size=page_size)

    @app.get("/api/devices/{device_id:path}")
    def device_detail(device_id: str) -> Any:
        payload = _device_payloads().detail(dataset(), device_id)
        if payload is None:
            raise HTTPExceptionCompat(
                404,
                "device_not_found",
                "unknown device identifier: " + device_id,
                "device identifiers look like device:openfda_510k:K123456 or an FDA identifier such as K123456",
            )
        try:
            from medradar.radar.flagship_evidence import resolve_for_payload
            _flagship = resolve_for_payload(payload, fallback_query=device_id)
            if _flagship:
                payload["flagship_evidence"] = _flagship
        except Exception:  # noqa: BLE001 - flagship layer must not break the existing device API
            pass
        return payload

    @app.get("/api/device-families/{family_id:path}")
    def device_family(family_id: str) -> Any:
        payload = _device_payloads().family_payload(dataset(), family_id)
        if payload is None:
            raise HTTPExceptionCompat(
                404,
                "family_not_found",
                "unknown device family: " + family_id,
                "family identifiers look like family:pma:P980016",
            )
        return payload

    # ---------------------------------------------------------------- compare
    @app.get("/api/compare")
    def compare(orgs: str = Query(default=""), date_from: str | None = Query(default=None, alias="from"),
                date_to: str | None = Query(default=None, alias="to"), types: str | None = None,
                basis: str | None = None, review: str | None = None) -> Any:
        data = dataset()
        keys = _parse_csv(orgs)
        if not keys:
            raise HTTPExceptionCompat(400, "missing_orgs", "orgs is required (comma separated organization keys)")
        try:
            event_types = _parse_event_types(types)
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))
        raise_for_basis(basis)
        if review and review not in REVIEW_FILTERS:
            raise HTTPExceptionCompat(400, "bad_review", "review must be one of " + ", ".join(REVIEW_FILTERS))
        try:
            return build_compare(
                data,
                keys,
                date_from,
                date_to,
                event_types or None,
                basis=None if basis in (None, "", "current_group") else basis,
                review=None if review in (None, "", "any") else review,
            )
        except KeyError as error:
            raise HTTPExceptionCompat(404, "organization_not_found", "unknown organization key: " + str(error).strip("'"))
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))

    # ---------------------------------------------------------------- exports
    # ---------------------------------------------------------------- intelligence brief (PRODUCT-004)
    def _brief_request(data: Dataset, mode: str, org: str | None, orgs: str | None, device: str | None,
                       years: str | None, date_from: str | None, date_to: str | None, types: str | None,
                       basis: str | None, review: str | None) -> dict[str, Any]:
        """Parse and build one brief. Shared by the JSON endpoint and both exports."""
        if mode not in ("company", "compare", "device"):
            raise HTTPExceptionCompat(400, "bad_mode", "mode must be company, compare or device")
        try:
            event_types = _parse_event_types(types)
            year_value = _parse_int(years, "years", 5, 1, 30) if years else None
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))
        if review and review not in REVIEW_FILTERS:
            raise HTTPExceptionCompat(400, "bad_review", "review must be one of " + ", ".join(REVIEW_FILTERS))
        raise_for_basis(basis)
        if date_from or date_to:
            # An explicit window is a complete statement; a years selector is not applied on top.
            year_value = None
        try:
            return brief_module.build_brief(
                data,
                mode=mode,
                org=org,
                orgs=_parse_csv(orgs),
                device=device,
                years=year_value,
                date_from=date_from,
                date_to=date_to,
                event_types=event_types or None,
                basis=basis or "current_group",
                review=None if review in (None, "", "any") else review,
                pipeline_db=app.state.pipeline_db,
            )
        except KeyError as error:
            key = str(error).strip("'")
            code = "device_not_found" if mode == "device" else "organization_not_found"
            raise HTTPExceptionCompat(404, code, "unknown identifier: " + key)
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))

    @app.get("/api/brief")
    def brief(mode: str = "company", org: str | None = None, orgs: str | None = None, device: str | None = None,
              years: str | None = None, date_from: str | None = Query(default=None, alias="from"),
              date_to: str | None = Query(default=None, alias="to"), types: str | None = None,
              basis: str | None = None, review: str | None = None) -> Any:
        """The Intelligence Brief: a question, a scope, findings, evidence and limitations."""
        payload = _brief_request(dataset(), mode, org, orgs, device, years, date_from, date_to, types, basis, review)
        return payload

    @app.get("/api/brief/explain")
    def brief_explain(metric: str = Query(default=""), org: str | None = None, orgs: str | None = None,
                      years: str | None = None, date_from: str | None = Query(default=None, alias="from"),
                      date_to: str | None = Query(default=None, alias="to"), types: str | None = None,
                      basis: str | None = None, review: str | None = None) -> Any:
        """Definition, numerator, denominator and the records behind one comparison metric."""
        data = dataset()
        if not metric:
            raise HTTPExceptionCompat(400, "missing_metric", "metric is required")
        try:
            event_types = _parse_event_types(types)
            year_value = _parse_int(years, "years", 5, 1, 30) if years else None
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))
        if review and review not in REVIEW_FILTERS:
            raise HTTPExceptionCompat(400, "bad_review", "review must be one of " + ", ".join(REVIEW_FILTERS))
        raise_for_basis(basis)
        if date_from or date_to:
            year_value = None
        keys = _parse_csv(orgs) or _parse_csv(org)
        try:
            return brief_module.explain_metric(
                data, metric=metric, org_keys=keys, years=year_value, date_from=date_from, date_to=date_to,
                event_types=event_types or None, basis=basis or "current_group",
                review=None if review in (None, "", "any") else review,
            )
        except KeyError as error:
            raise HTTPExceptionCompat(404, "organization_not_found", "unknown organization key: " + str(error).strip("'"))
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))

    @app.get("/api/export/brief.md")
    def export_brief_md(mode: str = "company", org: str | None = None, orgs: str | None = None,
                        device: str | None = None, years: str | None = None,
                        date_from: str | None = Query(default=None, alias="from"),
                        date_to: str | None = Query(default=None, alias="to"), types: str | None = None,
                        basis: str | None = None, review: str | None = None, lang: str = "en") -> Any:
        """The Intelligence Brief as a Markdown deliverable (English or Chinese)."""
        payload = _brief_request(dataset(), mode, org, orgs, device, years, date_from, date_to, types, basis, review)
        language = lang if lang in ("en", "zh") else "en"
        body = brief_module.brief_markdown(payload, language)
        headers = {"Content-Disposition": 'attachment; filename="' + brief_module.brief_filename(payload) + '"'}
        return Response(content=body.encode("utf-8"), media_type="text/markdown; charset=utf-8", headers=headers)

    @app.get("/api/export/brief-evidence.csv")
    def export_brief_evidence(mode: str = "company", org: str | None = None, orgs: str | None = None,
                              device: str | None = None, years: str | None = None,
                              date_from: str | None = Query(default=None, alias="from"),
                              date_to: str | None = Query(default=None, alias="to"), types: str | None = None,
                              basis: str | None = None, review: str | None = None) -> Any:
        """The Evidence Appendix: one row per supporting record, with official URLs."""
        data = dataset()
        payload = _brief_request(data, mode, org, orgs, device, years, date_from, date_to, types, basis, review)
        body = brief_module.brief_evidence_csv(data, payload)
        rows = body.count("\n") - 1
        headers = {
            "Content-Disposition": 'attachment; filename="' + brief_module.brief_filename(payload).replace(".md", "-evidence.csv") + '"',
            "X-MedRadar-Provenance": provenance_header(data, {"brief": mode, "org": org or "", "orgs": orgs or "", "device": device or ""}),
            "X-MedRadar-Records": str(max(rows, 0)),
        }
        return Response(content=body.encode("utf-8"), media_type="text/csv; charset=utf-8", headers=headers)

    @app.get("/api/export/events.csv")
    def export_events_csv(org: str | None = None, types: str | None = None,
                          date_from: str | None = Query(default=None, alias="from"),
                          date_to: str | None = Query(default=None, alias="to"), category: str | None = None,
                          q: str | None = None, review: str | None = None, basis: str | None = None,
                          product_code: str | None = None,
                          sort: str = "event_date_desc") -> Any:
        data = dataset()
        try:
            event_types = _parse_event_types(types)
            categories = _parse_csv(category)
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))
        if review and review not in REVIEW_FILTERS:
            raise HTTPExceptionCompat(400, "bad_review", "review must be one of " + ", ".join(REVIEW_FILTERS))
        raise_for_basis(basis)
        org_keys = _parse_csv(org)
        unknown = [key for key in org_keys if data.organization(key) is None]
        if unknown:
            raise HTTPExceptionCompat(400, "unknown_organization", "unknown organization key(s): " + ", ".join(unknown))
        filtered = data.filter_events(org_keys=org_keys or None, event_types=event_types or None, date_from=date_from,
                                      date_to=date_to, categories=categories or None, query=q,
                                      review=None if review in (None, "", "any") else review,
                                      basis=None if basis in (None, "", "current_group") else basis,
                                      product_code=product_code)
        ordered = data.sort_events(filtered, sort)
        body = events_csv(data, ordered, basis=basis or "current_group")
        filters = {"org": org_keys, "types": event_types, "from": date_from, "to": date_to, "category": categories,
                   "product_code": product_code, "q": q, "review": review, "basis": basis or "current_group"}
        headers = {
            "Content-Disposition": 'attachment; filename="' + csv_filename(data) + '"',
            "X-MedRadar-Provenance": provenance_header(data, filters),
            "X-MedRadar-Records": str(len(ordered)),
        }
        return Response(content=body.encode("utf-8"), media_type="text/csv; charset=utf-8", headers=headers)

    @app.get("/api/export/compare.md")
    def export_compare_md(orgs: str = Query(default=""), date_from: str | None = Query(default=None, alias="from"),
                          date_to: str | None = Query(default=None, alias="to"), types: str | None = None,
                          basis: str | None = None, review: str | None = None) -> Any:
        data = dataset()
        keys = _parse_csv(orgs)
        if not keys:
            raise HTTPExceptionCompat(400, "missing_orgs", "orgs is required")
        raise_for_basis(basis)
        if review and review not in REVIEW_FILTERS:
            raise HTTPExceptionCompat(400, "bad_review", "review must be one of " + ", ".join(REVIEW_FILTERS))
        try:
            event_types = _parse_event_types(types)
            body = compare_markdown(
                data,
                keys,
                date_from,
                date_to,
                event_types or None,
                basis=None if basis in (None, "", "current_group") else basis,
                review=None if review in (None, "", "any") else review,
            )
        except KeyError as error:
            raise HTTPExceptionCompat(404, "organization_not_found", "unknown organization key: " + str(error).strip("'"))
        except ValueError as error:
            raise HTTPExceptionCompat(400, "bad_request", str(error))
        headers = {"Content-Disposition": 'attachment; filename="' + compare_markdown_filename(keys, data) + '"'}
        return Response(content=body.encode("utf-8"), media_type="text/markdown; charset=utf-8", headers=headers)

    @app.get("/api/export/organization.md")
    def export_organization_md(key: str = Query(default="")) -> Any:
        data = dataset()
        if not key or data.organization(key) is None:
            raise HTTPExceptionCompat(404, "organization_not_found", "unknown organization key: " + key)
        body = organization_markdown(data, key)
        headers = {"Content-Disposition": 'attachment; filename="' + organization_markdown_filename(key, data) + '"'}
        return Response(content=body.encode("utf-8"), media_type="text/markdown; charset=utf-8", headers=headers)

    @app.get("/api/export/devices.csv")
    def export_devices_csv(q: str | None = None, org: str | None = None, product_code: str | None = None,
                           category: str | None = None, pathway: str | None = None, relation: str | None = None,
                           sort: str = "relevance") -> Any:
        data = dataset()
        payloads = _device_payloads()
        if org and data.organization(org) is None:
            raise HTTPExceptionCompat(400, "unknown_organization", "unknown organization key: " + org)
        result = payloads.explorer(
            data,
            q=q,
            organization=org,
            product_code=product_code,
            category=category,
            pathway=pathway,
            relation=None if relation in (None, "", "any") else relation,
            page=1,
            page_size=100,
            sort=sort,
        )
        # CSV must contain every matching row, not the first page: rebuild without paging.
        all_rows = payloads.explorer(
            data,
            q=q,
            organization=org,
            product_code=product_code,
            category=category,
            pathway=pathway,
            relation=None if relation in (None, "", "any") else relation,
            page=1,
            page_size=result["total"] or 1,
            sort=sort,
        )
        rows = []
        index = data.device_index()
        for item in all_rows["items"]:
            device = index.devices.get(item["device_id"])
            if device is None:
                continue
            rows.append({"device": device, "counts": item["counts"], "organization_display": item.get("organization_display")})
        body = payloads.devices_csv(data, rows)
        filters = {"q": q, "org": org, "product_code": product_code, "category": category, "pathway": pathway, "relation": relation}
        headers = {
            "Content-Disposition": 'attachment; filename="medradar-devices-' + str(data.collected_at)[:10] + '.csv"',
            "X-MedRadar-Provenance": provenance_header(data, filters),
            "X-MedRadar-Records": str(len(rows)),
        }
        return Response(content=body.encode("utf-8"), media_type="text/csv; charset=utf-8", headers=headers)

    @app.get("/api/export/device.md")
    def export_device_md(device: str = Query(default="")) -> Any:
        payloads = _device_payloads()
        data = dataset()
        if not device:
            raise HTTPExceptionCompat(400, "missing_device", "device is required (a device id or an FDA identifier)")
        body = payloads.device_markdown(data, device)
        if body is None:
            raise HTTPExceptionCompat(404, "device_not_found", "unknown device identifier: " + device)
        headers = {"Content-Disposition": 'attachment; filename="medradar-device-' + device.replace(":", "-") + '.md"'}
        return Response(content=body.encode("utf-8"), media_type="text/markdown; charset=utf-8", headers=headers)

    # ---------------------------------------------------------------- transparency
    @app.get("/api/metrics")
    def metrics() -> Any:
        """Every attribution/coverage claim the product makes, with definitions and UNKNOWNs."""
        data = dataset()
        payload = data.metrics()
        payload["snapshot"] = data.snapshot_ref()
        payload["freshness"] = data.freshness()
        payload["metric_definitions"] = status_module.metric_definitions()
        return payload

    @app.get("/api/ownership")
    def ownership() -> Any:
        """Ownership relations: what is verified, with dates and sources, and what is UNKNOWN."""
        registry = ownership_module.ownership()
        return {
            "schema": "medradar.ownership.v1",
            "updated_at": registry.updated_at,
            "note": registry.note,
            "concepts": {
                "original_applicant": "The exact applicant string FDA recorded on the record.",
                "historical_owner": "Who controlled the filing entity when the event happened; stated only where an independent source with an effective date exists.",
                "current_group": "The tracked organization the entity belongs to today; this is what the product counts by default.",
            },
            "relations": [relation.to_public() for relation in registry.relations],
            "verified_count": sum(1 for relation in registry.relations if relation.verified),
            "unresolved_count": sum(1 for relation in registry.relations if not relation.verified),
            "organizations_with_verified_history": sorted(
                {relation.organization_key for relation in registry.relations if relation.verified}
            ),
        }

    @app.get("/api/coverage")
    def coverage() -> Any:
        data = dataset()
        organizations = []
        for org in sorted(data.registry.organizations, key=lambda item: item.display_name.casefold()):
            stats = data.org_stats.get(org.key)
            organizations.append({
                "key": org.key,
                "display_name": org.display_name,
                "records": stats.counts["records"] if stats else 0,
                "sources": [
                    {"source_id": row["source_id"], "records": row["records"],
                     "min_event_date": row["min_event_date"], "max_event_date": row["max_event_date"]}
                    for row in (stats.sources if stats else [])
                ],
                "pending_review_spellings": len([item for item in data.registry.accepted_spellings_by_org.get(org.key, ()) if item.review == "pending_review"]),
            })
        audit = _collection_audit(data)
        counts = data.manifest.get("counts") or {}
        files = data.manifest.get("files") or {}
        return {
            "snapshot": data.snapshot_ref(),
            "freshness": data.freshness(),
            "sources": data.sources(),
            "organizations": organizations,
            "collection_audit": audit,
            "out_of_scope": dataset_module.OUT_OF_SCOPE,
            "time_semantics": dataset_module.TIME_SEMANTICS,
            "manifest": {
                "id": data.snapshot_id,
                "collected_at": data.collected_at,
                "collection_started_at": data.manifest.get("collection_started_at"),
                "openfda_last_updated": (data.manifest.get("openfda") or {}).get("last_updated"),
                "request_count": data.manifest.get("request_count"),
                "response_bytes": data.manifest.get("response_bytes"),
                "organization_count": data.manifest.get("organization_count"),
                "counts": counts,
                "data_quality": data.manifest.get("data_quality") or {},
                "errors": data.manifest.get("errors") or [],
                "files": [
                    {"name": name, "sha256": meta.get("sha256"), "bytes": meta.get("bytes"), "records": meta.get("records")}
                    for name, meta in files.items()
                ],
                "notes": data.manifest.get("notes") or [],
            },
            "limitations": data.limitations(),
            "metrics": data.metrics_summary(),
            "status_vocabulary": status_module.status_summary(data.registry.status_counts()),
            "attribution_summary": {
                "accepted_spellings": len(data.registry.decisions),
                "verified_spellings": sum(1 for decision in data.registry.decisions.values() if decision.verified),
                "rule_verified_spellings": sum(1 for decision in data.registry.decisions.values() if decision.rule_verified),
                "proposed_spellings": sum(1 for decision in data.registry.decisions.values() if decision.provisional),
                "curated_spellings": sum(1 for decision in data.registry.decisions.values() if decision.verified),
                "pending_review_spellings": sum(1 for decision in data.registry.decisions.values() if decision.provisional),
                "rejected_spellings": sum(len(org.reject_exact) for org in data.registry.organizations),
                "unattributed_applicant_strings": len(audit["unattributed"]),
                "unattributed_records": len(data.events) - data.global_counts["records"],
                "review_ledger_decisions_applied": data.review_overlay_applied,
            },
            "reproduce": {
                "collect": "python scripts/product_collect.py",
                "curate": "python scripts/product_curate_aliases.py --apply",
                "serve": "python -m medradar web --port 8787",
                "test": "python -m pytest tests/product -q",
            },
        };

    def _collection_audit(data: Dataset) -> dict[str, Any]:
        tokens = []
        for entry in data.manifest.get("organizations") or []:
            for query in entry.get("queries") or []:
                tokens.append({
                    "token": entry.get("key") or "",
                    "org_key": entry.get("key") or "",
                    "endpoint": query.get("source_id") or "",
                    "records_retrieved": int(query.get("records") or 0),
                    "pages": int(query.get("pages") or 0),
                    "urls": (query.get("urls") or [])[:3],
                })
        unattributed = []
        rejected = []
        for row in data.applicants:
            name = str(row.get("applicant_name") or "")
            decision, rejection = data.registry.decide(name)
            if decision is not None:
                continue
            if rejection is not None:
                rejected.append({"applicant_name": name, "org_key": rejection.organization_key, "reason": rejection.reason})
            else:
                unattributed.append({
                    "applicant_name": name,
                    "records": int(row.get("records") or 0),
                    "endpoints": sorted((row.get("by_source") or {}).keys()),
                })
        unattributed.sort(key=lambda item: -item["records"])
        return {"tokens": tokens, "unattributed": unattributed, "rejected": rejected}

    @app.get("/api/attribution")
    def attribution() -> Any:
        data = dataset()
        decisions = []
        for org in data.registry.organizations:
            for decision in data.registry.accepted_spellings_by_org.get(org.key, ()):
                row = data.applicant_by_name.get(decision.applicant_name) or {}
                decisions.append({
                    "organization_key": org.key,
                    "organization_display": org.display_name,
                    "applicant_name": decision.applicant_name,
                    "basis": decision.basis,
                    "review": decision.review,
                    "status": decision.status,
                    "status_label_en": status_module.STATUS_LABELS_EN.get(decision.status, decision.status),
                    "status_label_zh": status_module.STATUS_LABELS_ZH.get(decision.status, decision.status),
                    "verified": decision.verified,
                    "rule_verified": decision.rule_verified,
                    "provisional": decision.provisional,
                    "rule": decision.rule,
                    "rule_detail": decision.rule_detail,
                    "evidence": [item.to_public() for item in decision.evidence] or [{"evidence_type": "registry_record", "note": decision.source or "registry"}],
                    "evidence_count": len(decision.evidence),
                    "reviewer": decision.reviewer,
                    "reviewer_kind": decision.reviewer_kind,
                    "decision_uid": decision.decision_uid,
                    "record_count": int(row.get("records") or 0),
                })
        decisions.sort(key=lambda item: (-item["record_count"], item["organization_key"], item["applicant_name"]))
        rejected = []
        unmatched = []
        for row in data.applicants:
            name = str(row.get("applicant_name") or "")
            decision, rejection = data.registry.decide(name)
            if decision is not None:
                continue
            if rejection is not None:
                rejected.append({"applicant_name": name, "organization_key": rejection.organization_key, "reason": rejection.reason})
            else:
                unmatched.append({
                    "applicant_name": name,
                    "records": int(row.get("records") or 0),
                    "endpoints": sorted((row.get("by_source") or {}).keys()),
                    "seen_with_tokens": sorted((row.get("by_org_scope") or {}).keys()),
                })
        unmatched.sort(key=lambda item: -item["records"])
        return {
            "decisions": decisions,
            "rejected": rejected,
            "unmatched": unmatched,
            "policy": [
                "Attribution is exact applicant-name matching after case folding and whitespace collapse; the verbatim string is preserved.",
                "No fuzzy, prefix or substring matching is used for attribution.",
                "Strings not in the registry stay unattributed and are counted in the audit, never folded into an organization.",
                "Each mapping carries a verification status: proposed (no verification), rule_verified (deterministic rule), evidence_verified (independent document recorded) or human_reviewed (named human decision).",
                "Rule-verified is NOT human review and is reported separately from curated share.",
                "Only the internal review workspace can change a mapping; the public API is read-only.",
            ],
            "status_counts": data.registry.status_counts(),
            "snapshot": data.snapshot_ref(),
        }

    # ---------------------------------------------------------------- extension point
    # Anything registered here is matched before the SPA catch-all below.
    # RADAR-001: the Live Intelligence Radar and the Company Technology Graph are mounted as a
    # separate read-only router. Its absence (no radar data directory) is a visible 503 from
    # the radar endpoints, never a broken workbench.
    resolved_radar = radar_dir if radar_dir is not None else os.environ.get("MEDRADAR_RADAR_DIR")
    if resolved_radar:
        try:
            from ..radar.api import RadarService, build_router
            from ..radar.pages import pages_router

            radar_service = RadarService(resolved_radar)
            radar_router = build_router(radar_service)
            app.include_router(radar_router)
            # R201 measured: the observer on tc2 and /ops both use the public
            # /api/outside-beacon promise, but build_router's /api/radar prefix
            # mounted it only at /api/radar/outside-beacon. GET was404 and POST
            # hit the GET-only unknown-api catch-all as405, so no outside reading
            # was ever stored. Expose the promised compatibility path using the
            # same authenticated endpoint functions, before the catch-all.
            for _beacon_route in radar_router.routes:
                if getattr(_beacon_route, "path", "") != "/api/radar/outside-beacon":
                    continue
                app.add_api_route(
                    "/api/outside-beacon",
                    _beacon_route.endpoint,
                    methods=sorted(getattr(_beacon_route, "methods", None) or ()),
                    name=f"{_beacon_route.name}_public_alias",
                    include_in_schema=False,
                )
            # PROACTIVE-001 研究节点接口：令牌缺失时一律 503，挂上不改变现有行为。
            from ..radar.api import build_research_router

            app.include_router(build_research_router(radar_service))
            # SCHOLAR-001A: local academic search + external scholarly sources.
            from ..radar.scholar_api import router as scholar_router
            app.include_router(scholar_router)
            from ..radar.scholar_pages import router as scholar_pages_router
            app.include_router(scholar_pages_router)
            # Reader-facing pages are mounted at the site root, before the SPA catch-all below.
            # A device dossier under /api/... is a page nobody finds; this is the entry a person
            # types, links and shares. The page layer reads the technology map through the same
            # endpoint the API exposes, rather than growing a second implementation of it.
            endpoints = {route.path: route.endpoint for route in radar_router.routes}
            app.include_router(pages_router(radar_service, endpoints=endpoints))
            app.state.radar_dir = str(resolved_radar)

            # Touch the stores once, off the request path. Measured: a freshly restarted process
            # answered its first device page in 15 s because the index pages for a 5.2M-row table
            # had never been read; every request after that took 0.3 s.
            def _warm() -> None:
                try:
                    from ..radar.scholar import warmup as scholar_warmup
                    scholar_warmup()
                except Exception:  # noqa: BLE001
                    pass
                try:
                    from ..radar.pages import warmup

                    warmup(radar_service)
                except Exception:  # noqa: BLE001 - a warm-up must never take the app down
                    pass

            # Round 132（硬化工期 4/30）：这个线程与 systemd 的 `medradar-warm` **重复**，而且时机最差——
            # 它在页面最冷、`/healthz` 最需要答的时候抢同一份 CPU 与锁。py-spy 抓到的现场：`medradar-warmup`
            # 线程在 `_brand_table` 里烧了 88 秒 CPU，主线程卡在 `futex_wait_queue`，`/healthz`（async、不碰库）超时 8 秒。
            # 有 systemd warm unit 的部署把这个关掉（`MEDRADAR_INPROCESS_WARMUP=0`）；没有 unit 的部署保持默认开启。
            if os.environ.get("MEDRADAR_INPROCESS_WARMUP", "1").strip().lower() not in ("0", "off", "no", "false"):
                threading.Thread(target=_warm, name="medradar-warmup", daemon=True).start()
        except Exception as error:  # pragma: no cover - the workbench must still start
            app.state.radar_error = f"{type(error).__name__}: {error}"
    if setup is not None:
        setup(app)

    # ---------------------------------------------------------------- static UI
    @app.get("/healthz")
    async def healthz() -> Any:
        """Liveness only: no data, no database access, no filesystem path.

        The public alpha gate leaves this path unauthenticated on purpose, so a proxy or a
        systemd check can ask "is the process serving?" without being able to read anything.

        Round 129 (hardening 1/30): **async, deliberately.** As a plain `def` this ran on anyio's worker
        threadpool, the same pool the heavy page handlers occupy. Measured on the box: 20 sequential
        /healthz calls had a worst case of **10.0 s**, because every worker token was held by a page
        query, and the watchdog counted three of those as a dead service - 22 restarts in three hours.
        A liveness probe must answer even when every worker is busy, so it stays on the event loop and
        touches nothing that can block.
        """
        return {"status": "ok", "service": "medradar-radar-alpha"}

    # Round 199 (program decision): the React workbench is retired. The product is the server-rendered site mounted above, which owns `/` and
    # every real route; the SPA's index, static pass-through and catch-all are gone, so an unknown path is a 404 again instead of a shell
    # calling APIs this build never implemented (measured: the old bundle called /api/health and /api/search - both 404).
    # Unknown API paths must answer in JSON, not fall through to FastAPI's HTML-ish default: `/api/nope` used to hit the SPA catch-all, which
    # raised the structured 404. Removing the catch-all dropped that contract, and a test caught it (`test_unknown_api_route_is_json_404`).
    @app.get("/api/{path:path}")
    def unknown_api(path: str) -> Any:
        raise HTTPExceptionCompat(404, "not_found", "unknown API route: /api/" + path)

    @app.get("/favicon.svg")
    def favicon() -> Any:
        return Response(
            content=('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
                     '<rect width="32" height="32" rx="7" fill="#0f766e"/>'
                     '<path d="M7 22V10h3.2l3 7 3-7H19v12h-2.6V14l-2.8 6.6h-1.9L9.6 14v8z" fill="#fff"/>'
                     '</svg>'),
            media_type="image/svg+xml")

    @app.get("/favicon.ico")
    def favicon_ico() -> Any:
        return RedirectResponse("/favicon.svg", status_code=307)

    @app.exception_handler(HTTPExceptionCompat)
    async def handle_http_error(request: Request, exc: "HTTPExceptionCompat") -> JSONResponse:
        return _error(exc.status_code, exc.code, exc.message, exc.hint)

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        # Never return an internal exception message to a client. On the public alpha that was
        # literally leaking Python signatures; the reference is for the operator's journal.
        import logging
        import uuid

        reference = uuid.uuid4().hex[:12]
        logging.getLogger("medradar.web").exception(
            "unhandled error reference=%s path=%s", reference, request.url.path
        )
        return _error(500, "internal_error",
                      "The server could not complete this request.",
                      f"reference {reference}; retry, and if it persists report this reference")

    # ---------------------------------------------------------------- public alpha
    # LAUNCH-001: when the deployment is published, every request passes the alpha gate
    # (Authentication + read-only method + route allowlist + failure rate limit). It is applied
    # last so it wraps the fully-assembled application, and it is opt-in per deployment.
    from ..radar.alpha_gate import install_alpha_gate

    return install_alpha_gate(app)


class HTTPExceptionCompat(Exception):
    def __init__(self, status_code: int, code: str, message: str, hint: str | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.hint = hint
