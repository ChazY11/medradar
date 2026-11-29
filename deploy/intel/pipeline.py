#!/usr/bin/env python3
"""MedRadar intel pipeline: crawl -> OCR -> MAUDE sweep, strictly sequential.

Why sequential: bandwidth is the binding constraint, not request rate. Measured on the China
host, one product-code sweep at 40 pages x 2.2 MB is 88 MB, and running OCR alongside the crawl
cut document throughput from 1.20/s to 0.27/s. Serialising the stages is the whole design.

Every stage is resumable from state on disk, so a kill costs at most the document in flight.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback

RELEASE = os.environ.get("MEDRADAR_RELEASE", "/srv/medradar/radar/releases/app-intel")
INTEL = "/srv/medradar/intel"
CORPUS = os.path.join(INTEL, "corpus510k")
REFERENCE = "/srv/medradar/reference_slim.db"
LOG = os.path.join(INTEL, "pipeline.log")
SINCE, UNTIL = "2010-06-01", "2023-12-31"
RATE = 3.0
#: How long an all-stages-no-work pass waits before looking again.
IDLE_SLEEP = 1800

sys.path.insert(0, RELEASE)


def log(message: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except OSError:
        pass


def fetcher(host_rate: float = RATE):
    from medradar.radar.http import HostPolicy, PoliteFetcher
    return PoliteFetcher(
        user_agent="MedRadar/0.1 (+https://github.com/ChazY11/medradar; research; "
                   "contact: repository owner)",
        policies={
            "api.fda.gov": HostPolicy(requests_per_second=host_rate),
            "www.accessdata.fda.gov": HostPolicy(requests_per_second=host_rate,
                                                 timeout_seconds=90.0),
        },
        max_requests=50_000_000,
    )


# --------------------------------------------------------------------------- stages
def stage_crawl(max_passes: int = 50) -> int:
    from medradar.radar.documents import DocumentStore
    from medradar.radar.fda_corpus import (SUMMARY_PDF_FLOOR, build_corpus,
                                           collect_510k_index)
    store = DocumentStore(CORPUS)
    for attempt in range(1, max_passes + 1):
        have = len(list(store.root.glob("*.json")))
        log(f"crawl pass {attempt}: {have:,} documents on disk")
        client = fetcher()
        index = collect_510k_index(client, since=SUMMARY_PDF_FLOOR, until=UNTIL,
                                   emit=lambda line: log(line.strip()))
        log(f"index {len(index):,} filings in range")

        def progress(stats, entry, _t0=time.time()):
            if stats.attempted % 500:
                return
            rate = stats.attempted / max(time.time() - _t0, 1)
            log(f"{stats.attempted:,}/{len(index):,} text={stats.with_text:,} "
                f"noext={stats.no_text_layer} nopub={stats.not_published} "
                f"err={stats.errored} | {rate:.2f}/s")

        stats = build_corpus(client, store, index, progress=progress)
        summary = stats.summary()
        log("crawl pass done: " + json.dumps(summary, ensure_ascii=False)[:400])
        if summary.get("stop_reason") in (None, ""):
            log("crawl complete")
            break
        time.sleep(30)
    # Work done is documents fetched, not documents walked: every cached entry counts as
    # attempted, so attempted alone would always look like work.
    return {"work": max(int(summary.get("attempted", 0))
                        - int(summary.get("skipped_cached", 0)), 0)}


def stage_ocr(limit: int | None = None) -> int:
    """OCR every sidecar still marked no_text_layer, upgrading it in place."""
    import pypdfium2  # noqa: F401  (fail early if the rasteriser is missing)
    from medradar.radar.documents import derive_510k_pdf_url, split_sections
    sys.path.insert(0, os.path.join(RELEASE, "tools"))
    from ocr_scan import engine_version, find_tesseract, ocr_pdf

    engine = find_tesseract()
    if not engine:
        log("OCR: tesseract not found, skipping stage")
        return 0
    version = engine_version(engine)
    pending = []
    for name in sorted(os.listdir(CORPUS)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(CORPUS, name)
        try:
            with open(path, encoding="utf-8") as handle:
                payload = json.load(handle)
        except (OSError, ValueError):
            continue
        if payload.get("status") == "no_text_layer":
            pending.append((path, payload))
    if limit:
        pending = pending[:limit]
    log(f"OCR: {len(pending):,} scanned documents pending ({version})")

    client = fetcher()
    stats = {"ok": 0, "empty": 0, "fetch_failed": 0, "errored": 0}
    for index, (path, payload) in enumerate(pending, start=1):
        k_number = str(payload.get("identifier") or "").strip().upper()
        try:
            result = client.get_bytes(derive_510k_pdf_url(k_number), allow_not_found=True)
            if result.status != 200 or not result.payload:
                stats["fetch_failed"] += 1
                continue
            outcome = ocr_pdf(result.payload, engine=engine)
            text = outcome["text"]
            if not text:
                stats["empty"] += 1
                payload["ocr_result"] = "empty"
            else:
                payload.update({
                    "status": "text", "text_source": "ocr",
                    "pdf_reason": payload.get("pdf_reason") or payload.get("note"),
                    "char_count": len(text), "text_chars": len(text),
                    "sections": split_sections(text),
                    "ocr_pages": outcome["pages_read"],
                    "ocr_pages_empty": outcome["pages_empty"],
                    "ocr_engine": version, "ocr_confidence_low": True,
                    "note": "text recovered by OCR from an image-only PDF; "
                            "not a publisher text layer",
                })
                payload.pop("http_status", None)
                with open(path[:-5] + ".txt", "w", encoding="utf-8") as handle:
                    handle.write(text)
                stats["ok"] += 1
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, ensure_ascii=False, indent=2)
        except Exception as error:  # noqa: BLE001
            stats["errored"] += 1
            payload["ocr_error"] = f"{type(error).__name__}: {error}"
            try:
                with open(path, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle, ensure_ascii=False, indent=2)
            except OSError:
                pass
        if index % 25 == 0:
            log(f"OCR {index:,}/{len(pending):,} {json.dumps(stats)}")
    log("OCR done: " + json.dumps(stats))
    return {"work": stats["ok"] + stats["empty"] + stats["errored"]}


def stage_sweep(pages_top: int = 15, pages_tail: int = 6, max_codes: int = 600) -> int:
    from medradar.radar.code_census import pending_codes
    from medradar.radar.failure_index import build_failure_index, index_summary
    from medradar.radar.reference import UdiReference

    reference = UdiReference(REFERENCE)
    # One JOIN instead of one round-trip per 510(k) document. The old loop issued 40,731 queries
    # against the same store the sweep then writes to, which is where 'database is locked' came
    # from; the census is a single statement.
    census, all_pending = pending_codes(reference)
    # A product code that genuinely has no MAUDE events never enters the index, so counting
    # "codes present in the index" as "codes done" re-swept those same codes every cycle
    # (measured: 108 codes, six pages each, every 30 minutes, all returning zero rows).
    already = set(reference.kv_get("failure_codes_done", []) or [])
    pending = [code for code in all_pending if code not in already][:max_codes]
    log(f"sweep: {len(census)} codes known, {len(already)} recorded as done, "
        f"{len(all_pending)} absent from the index, {len(pending)} selected this batch")
    client = fetcher(4.0)
    written = 0
    done = set(already)
    for index, code in enumerate(pending, start=1):
        pages = pages_top if census.get(code, 0) >= 100 else pages_tail
        stats = build_failure_index(client, reference, [code], max_pages_per_code=pages)
        written += stats.rows_written
        done.add(code)
        reference.kv_set("failure_codes_done", sorted(done))
        if index % 10 == 0 or index == len(pending):
            log(f"sweep {index}/{len(pending)} rows={stats.rows_written} "
                f"blank={stats.rows_skipped} | index {json.dumps(index_summary(reference))}")
    summary = index_summary(reference)
    log("sweep done: " + json.dumps(summary))
    reference.close()
    # Work is rows written, not codes visited: a code with no events is a completed errand,
    # not work, and must not keep the unit out of its idle sleep.
    return {"work": written}


STAGES = {"crawl": stage_crawl, "ocr": stage_ocr, "sweep": stage_sweep}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=[*STAGES, "all"])
    args = parser.parse_args()
    order = ["crawl", "ocr", "sweep"] if args.stage == "all" else [args.stage]
    total_work = 0
    for stage in order:
        log(f"=== stage {stage} start ===")
        try:
            result = STAGES[stage]()
            total_work += int((result or {}).get("work", 0))
        except Exception:  # noqa: BLE001
            log(f"stage {stage} raised:\n" + traceback.format_exc()[:3000])
            if args.stage != "all":
                return 1
    if args.stage == "all" and total_work == 0:
        # Measured failure this fixes: every stage was a no-op (all 38,872 documents cached),
        # the unit exited 0 in two minutes, systemd restarted it, and seven such cycles tripped
        # StartLimitBurst -> the service stayed down. Idle must mean sleep, not restart.
        log(f"idle: nothing to do; sleeping {IDLE_SLEEP}s instead of cycling the unit")
        time.sleep(IDLE_SLEEP)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
