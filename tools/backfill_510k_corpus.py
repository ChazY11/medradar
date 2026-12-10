#!/usr/bin/env python3
"""Backfill the 510(k) summary corpus for a date range.

Round 606. Measurement that motivated this file, 2026-12-10:

    FDA 510(k) by decision year     disk corpus       gap
    2024   3,129                          1       3,128
    2025   3,225                        227       2,998
    2026   3,107                        908       2,199
                                     total gap    8,325

`medradar/radar/fda_corpus.py` has had `collect_510k_index()` and `build_corpus()` all along — it is a library with
`__all__` and no CLI, and nothing in the repository or in the timers called either function. So the corpus grew by
whatever the one-off run of the day happened to fetch, and stopped where it stopped. That is why 2024 has one
document: not a policy, an absence of a caller.

This is the caller.

    python tools/backfill_510k_corpus.py --since 2026-01-01 --until 2026-12-31 --limit 300
    python tools/backfill_510k_corpus.py --report

`--report` reads the store back and prints what is actually in it, per year, against the FDA totals below. It
touches nothing.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

#: Round 607. **A five-hour job whose progress cannot be read is a black box.**
#:
#: Measured 2026-12-10: the first backfill ran 36 minutes writing to `/tmp/backfill-2026.log` and the file stayed at
#: **0 lines**. Python block-buffers stdout when it is a pipe or a file, so every `emit=` line sat in a 8 KiB buffer
#: that had not filled yet. The only way to tell the run was alive was `ps` and counting files on disk — and the
#: count I was watching (`K26` prefixes) was the wrong number, because a 510(k) number's prefix is the
#: **submission** year while `--since/--until` filter the **decision** date. So a healthy run looked stalled.
#:
#: Line-buffering costs one syscall per line and removes both problems: `tail -f` works, and the progress line
#: carries the field names so the next reader does not have to guess what a number counts.
try:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
    sys.stderr.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
except (AttributeError, ValueError):  # pragma: no cover - older interpreter or a closed stream
    pass

from medradar.radar.documents import DocumentStore, fetch_510k_summary  # noqa: E402
from medradar.radar.fda_corpus import (  # noqa: E402
    DEFAULT_REQUESTS_PER_SECOND,
    SUMMARY_PDF_FLOOR,
    build_corpus,
    collect_510k_index,
)
from medradar.radar.http import HostPolicy, PoliteFetcher  # noqa: E402

DEFAULT_CORPUS = "/srv/medradar/intel/corpus510k"
USER_AGENT = "MedRadar/0.1 (+https://github.com/ChazY11/medradar; research)"

#: FDA's own counts **by decision year**, measured 2026-12-10 through `api.fda.gov/device/510k.json` with
#: `decision_date:[YYYY-01-01+TO+YYYY-12-31]`.
#:
#: Round 610: `--report` no longer subtracts these from its per-prefix counts. That subtraction compared a
#: submission year against a decision year — measured 2026-12-10, a `--since 2023-01-01` run reported
#: `skipped cached 3,145` (everything already present) while the table still showed a 「2023 gap」 of 1,530,
#: because those filings carry K22 and K23 prefixes and land in two other rows. The numbers stay because they
#: are the only authoritative statement of how many clearances FDA decided in each year, and `--index-only`
#: reports the same quantity live for any window. Labelled with the date because a count without one ages.
FDA_TOTALS_2026_12_10 = {
    2019: 2918, 2020: 2923, 2021: 3023, 2022: 3209,
    2023: 3346, 2024: 3129, 2025: 3225, 2026: 3107,
}


def fetcher_for(max_requests: int) -> PoliteFetcher:
    """Polite pacing for the two hosts this needs: the API and the document server."""
    return PoliteFetcher(
        user_agent=USER_AGENT,
        policies={
            "api.fda.gov": HostPolicy(requests_per_second=DEFAULT_REQUESTS_PER_SECOND,
                                      timeout_seconds=60.0),
            "www.accessdata.fda.gov": HostPolicy(requests_per_second=2.0, timeout_seconds=90.0),
        },
        max_requests=max_requests,
    )


def report(corpus: Path) -> int:
    store = DocumentStore(corpus)
    by_year: Counter[str] = Counter()
    not_published: Counter[str] = Counter()
    with_text = 0
    for path in store.root.glob("*.json"):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        ident = str(payload.get("identifier") or "")
        if len(ident) < 3 or not ident.startswith("K"):
            continue
        year = "20" + ident[1:3]
        by_year[year] += 1
        if str(payload.get("status")) == "not_published":
            not_published[year] += 1
        if payload.get("sections"):
            with_text += 1

    total = sum(by_year.values())
    print(f"  corpus: {corpus}")
    print(f"  documents: {total:,} · with sections: {with_text:,} "
          f"({with_text * 100 / total:.1f}%)" if total else "  documents: 0")
    print()
    # Round 610. **The gap column was removed, not fixed.**
    #
    # It compared two different subjects. `disk` here is keyed by the K-number prefix (the submission year);
    # `FDA_TOTALS` was measured with `decision_date:[YYYY-01-01+TO+YYYY-12-31]` (the decision year). Measured
    # 2026-12-10: a run of `--since 2023-01-01 --until 2023-12-31` reported `skipped cached 3,145` — every
    # filing already present — while this table still showed 「2023 gap 1,530」, because those filings carry K22
    # and K23 prefixes and land in two other rows. The column read like a backlog and was an artefact.
    #
    # The sidecar carries no `decision_date` (`identifier, status, text_chars, bytes, char_count, http_status,
    # from_cache, kind, note, pdf, sections, url`), and the URL only encodes the prefix, so nothing in the corpus
    # can be grouped by decision year. Rather than keep a number that cannot be right, the table now reports only
    # what it can prove: how many documents exist per K prefix, and how many of those are `not_published`.
    # Use `--index-only` against a window when a real gap is needed — the API returns the decision-year count.
    print("  by K-number prefix (submission year — NOT decision date):")
    print(f"  {'K-prefix':<9}{'documents':>10}{'not_published':>15}")
    for year in sorted(by_year):
        print(f"  {year:<9}{by_year[year]:>10,}{not_published[year]:>15,}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--corpus", default=DEFAULT_CORPUS,
                        help=f"corpus directory (default {DEFAULT_CORPUS})")
    parser.add_argument("--since", help=f"decision_date lower bound (>= {SUMMARY_PDF_FLOOR})")
    parser.add_argument("--until", help="decision_date upper bound")
    parser.add_argument("--limit", type=int, default=None,
                        help="stop after this many filings are attempted")
    parser.add_argument("--max-requests", type=int, default=4000,
                        help="HTTP request budget for this run (default 4000)")
    parser.add_argument("--report", action="store_true",
                        help="only read the store back and print coverage; fetches nothing")
    parser.add_argument("--index-only", action="store_true",
                        help="enumerate the index but do not download any document")
    # Round 653. **`Statement` filings were never requested, and they have documents.**
    #
    # Measured 2026-12-10 over the 129,462-row index: `statement_or_summary` is `Summary` 94,502,
    # `Statement` 26,005, empty 8,955 — and the corpus held exactly **one** `Statement` row (`K262470`,
    # 7,509 readable characters, `sections` = 1). Of the 26,005, **2,811** have a decision date on or after
    # `SUMMARY_PDF_FLOOR` (2010-06-01), so they are in range and simply were never asked for:
    # `collect_510k_index` filters on `statement_or_summary:"Summary"` by default, and the docstring justifies
    # that with 「48 % of the 120 newest filings returned 404」. A `Statement` filing is not a 404 — `K262470`
    # resolves at the same URL shape as a summary and reads fine. Its page shows the trade name, the
    # regulation number, the regulatory class and the product code, which is question 1 of the 17.
    # Round 734. **The corpus grows by date range, so a specific gap cannot be filled.**
    #
    # Measured 2026-12-10: `k510_lineage` names 29,589 distinct predecessors, and **11,911 of them have no
    # sidecar** — which is why only 256 of 4,000 lineage edges can be diffed. The date-range mode cannot
    # target those 11,911; a file of K numbers can.
    parser.add_argument("--only-k", help="file of K numbers, one per line; fetch exactly these")
    parser.add_argument("--include-statements", action="store_true",
                        help="also request `Statement` filings, which carry a clearance letter but no summary")
    args = parser.parse_args()

    corpus = Path(args.corpus)
    if args.report:
        return report(corpus)

    if args.only_k:
        # A targeted fill, through the same `fetch_510k_summary` + `DocumentStore` the date mode uses — no
        # second writer, no second sidecar shape (round 705's lesson: I once rebuilt a table that already
        # existed, 13× thinner).
        wanted = [ln.strip().upper() for ln in Path(args.only_k).read_text(encoding="utf-8").splitlines()
                  if ln.strip()]
        corpus.mkdir(parents=True, exist_ok=True)
        store = DocumentStore(corpus)
        fetcher = fetcher_for(args.max_requests)
        print(f"  --only-k: {len(wanted):,} 个 K 号，取自 {args.only_k}")
        print(f"  corpus: {corpus}")
        ok = empty = 0
        for index_no, k_number in enumerate(wanted, 1):
            try:
                record = fetch_510k_summary(fetcher, k_number, store=store)
                chars = int(getattr(record, "text_chars", 0) or 0)
            except Exception as error:  # noqa: BLE001 - one filing is not the run
                chars = 0
                print(f"     {k_number}: {type(error).__name__}", flush=True)
            if chars:
                ok += 1
            else:
                empty += 1
            if index_no % 20 == 0 or index_no == len(wanted):
                print(f"  {index_no}/{len(wanted)} · 有正文 {ok} · 无正文 {empty}", flush=True)
        print(f"  完成：有正文 {ok} · 无正文 {empty}")
        return 0

    # Round 655. **`--until` is not a decision a caller should have to make.**
    #
    # The guard below used to require both bounds. That is right for `--since` — the tool cannot guess where a
    # backfill should start — but the upper bound has exactly one sensible default: today. Requiring it forced the
    # unit to hard-code `--until 2099-12-31`, which makes the index enumerator walk 73 empty year windows after
    # today (measured 2026-12-10: `window 2088 … 2097`, about 1 s each) on every weekly run, forever, to collect
    # filings that do not exist yet.
    if not args.until:
        args.until = date.today().isoformat()
    if not args.since:
        parser.error("--since is required unless --report is given")
    if args.since < SUMMARY_PDF_FLOOR:
        print(f"  note: FDA publishes no summary PDF before {SUMMARY_PDF_FLOOR}; "
              f"clamping --since from {args.since}", file=sys.stderr)
        args.since = SUMMARY_PDF_FLOOR

    corpus.mkdir(parents=True, exist_ok=True)
    store = DocumentStore(corpus)
    fetcher = fetcher_for(args.max_requests)

    print(f"  window: {args.since} .. {args.until}")
    print(f"  corpus: {corpus}")
    print(f"  budget: {args.max_requests} requests at {DEFAULT_REQUESTS_PER_SECOND}/s")
    print()
    print("  enumerating the index...")
    index = collect_510k_index(
        fetcher, since=args.since, until=args.until, limit=args.limit,
        only_published_summary=not args.include_statements,
        emit=lambda msg: print(f"  {msg}"),
    )
    print(f"  index: {len(index):,} filings"
          + ("" if args.include_statements else " with a published summary"))
    if args.index_only:
        print("  --index-only: stopping before any document is fetched")
        return 0

    print()
    print("  building the corpus...")
    stats = build_corpus(
        fetcher, store, index, limit=args.limit,
        emit=lambda msg: print(f"  {msg}"),
    )
    print()
    print(f"  attempted {stats.attempted:,} · with_text {stats.with_text:,} · "
          f"not published {stats.not_published:,} · "
          f"no text layer {stats.no_text_layer:,} · errored {stats.errored:,} · "
          f"skipped cached {stats.skipped_cached:,}")
    if stats.sections_total:
        print(f"  sections extracted: {stats.sections_total:,} · chars: {stats.chars_total:,}")
    if stats.last_error:
        print(f"  last error: {stats.last_error}")
    if stats.stop_reason:
        print(f"  stop reason: {stats.stop_reason}")
    print(f"  fetcher: {fetcher.stats}")
    print()
    return report(corpus)


if __name__ == "__main__":
    raise SystemExit(main())
