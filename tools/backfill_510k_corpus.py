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

from medradar.radar.documents import DocumentStore  # noqa: E402
from medradar.radar.fda_corpus import (  # noqa: E402
    DEFAULT_REQUESTS_PER_SECOND,
    SUMMARY_PDF_FLOOR,
    build_corpus,
    collect_510k_index,
)
from medradar.radar.http import HostPolicy, PoliteFetcher  # noqa: E402

DEFAULT_CORPUS = "/srv/medradar/intel/corpus510k"
USER_AGENT = "MedRadar/0.1 (+https://github.com/ChazY11/medradar; research)"

#: FDA's own counts, measured 2026-12-10 through `api.fda.gov/device/510k.json` with
#: `decision_date:[YYYY-01-01+TO+YYYY-12-31]`. Kept here so `--report` can show a gap without calling the API,
#: and labelled with the date because a count without one ages into a lie.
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
    # Round 608. **The year column is the K-number prefix, which is the SUBMISSION year — not the decision date.**
    #
    # `--since/--until` filter `decision_date`, and FDA's K prefix is the year the application arrived. They differ
    # by one to two years, so the gap column here is only meaningful when read against `FDA_TOTALS` below — which
    # is also keyed by K prefix, not by decision year. Two numbers about the same subject, or the reader draws a
    # wrong conclusion: measured 2026-12-10, `K243348` was fetched under `--since 2026-01-01` and appears in the
    # 「2024」 row.
    print("  by K-number prefix (submission year — NOT decision date; --since/--until filter decision_date):")
    print(f"  {'K-prefix':<9}{'disk':>8}{'FDA':>8}{'gap':>8}{'not_pub':>10}")
    for year in sorted(by_year):
        have = by_year[year]
        fda = FDA_TOTALS_2026_12_10.get(int(year))
        gap = f"{fda - have:,}" if fda else "—"
        fda_text = f"{fda:,}" if fda else "—"
        print(f"  {year:<9}{have:>8,}{fda_text:>8}{gap:>8}{not_published[year]:>10,}")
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
    args = parser.parse_args()

    corpus = Path(args.corpus)
    if args.report:
        return report(corpus)

    if not args.since or not args.until:
        parser.error("--since and --until are required unless --report is given")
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
        emit=lambda msg: print(f"  {msg}"),
    )
    print(f"  index: {len(index):,} filings with a published summary")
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
