#!/usr/bin/env python3
"""Download the whole 510(k) index — k_number, decision_date, device_name, applicant, product_code.

Round 611. Why one file instead of patching 42,518 sidecars:

Measured 2026-12-10 through `api.fda.gov/device/510k.json`:

    total=129,462 for decision_date:[1990-01-01 TO 2026-12-31]
    999 per page  ·  963 records/second  ·  130 pages  ·  about 135 seconds
    k_number=>decision_date JSON is about 3.7 MB

The corpus sidecars carry no date at all — their fields are `identifier, status, text_chars, bytes,
char_count, http_status, from_cache, kind, note, pdf, sections, url` — so `/device` says 「批文确实没有日期可放」
and the nightly `--report` could not group by decision year. Rather than rewrite 42,518 files to add one field,
this writes one index the reader can join against.

It carries more than the date. `device_name` and `applicant` are the same facts our regex currently hunts for in
the letter head, and `statement_or_summary` says whether FDA published a summary at all — which is what tells an
empty corpus entry apart from a filing that never had one.

    python tools/fetch_510k_index.py                 # writes /srv/medradar/intel/510k_index.json
    python tools/fetch_510k_index.py --check          # read it back and report without fetching
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
    sys.stderr.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
except (AttributeError, ValueError):  # pragma: no cover
    pass

from medradar.radar.http import HostPolicy, PoliteFetcher  # noqa: E402

DEFAULT_OUT = "/srv/medradar/intel/510k_index.json"
ENDPOINT = "https://api.fda.gov/device/510k.json"
#: The corpus floor is 2010-06-01 (no summary PDF before that), but a clearance still has a date before it, and
#: 「when was this approved」 is asked about old devices too. 1990 covers everything the API returns in practice.
FIRST_YEAR = 1990
LAST_YEAR = 2026
PAGE = 999
USER_AGENT = "MedRadar/0.1 (+https://github.com/ChazY11/medradar; research)"


def windows() -> list[str]:
    """One search window per calendar year.

    Round 611b. **openFDA refuses `skip` beyond 25,000**, so a single window cannot be walked to the end:

        total=129,462 · page 27 (skip=25,974) → FetchError: 400 Bad Request

    A year holds at most ~3,350 clearances, so per-year windows never approach the cap and need 4 pages each.
    37 years × 4 pages is 148 requests instead of the 130 a single walk would have taken — the price of not
    being allowed to skip.
    """
    return [f"decision_date:[{y}-01-01+TO+{y}-12-31]" for y in range(FIRST_YEAR, LAST_YEAR + 1)]


def fetcher(max_requests: int) -> PoliteFetcher:
    return PoliteFetcher(
        user_agent=USER_AGENT,
        policies={"api.fda.gov": HostPolicy(requests_per_second=4.0, timeout_seconds=90.0)},
        max_requests=max_requests,
    )


def fetch(out: Path, max_pages: int | None) -> int:
    f = fetcher(max_requests=1200)
    records: dict[str, dict[str, object]] = {}
    total_declared = 0
    page_number = 0
    started = time.monotonic()

    for window in windows():
        skip = 0
        year_total = None
        while True:
            page_number += 1
            if max_pages is not None and page_number > max_pages:
                print(f"  stop: --max-pages {max_pages} reached")
                _write(out, records, total_declared, f)
                return 0
            url = f"{ENDPOINT}?search={window}&limit={PAGE}&skip={skip}"
            try:
                body = f.get_json(url)
            except Exception as e:  # noqa: BLE001
                print(f"  page {page_number} ({window[:24]}… skip={skip}): "
                      f"{type(e).__name__}: {str(e)[:120]} — moving to the next year")
                break
            if year_total is None:
                year_total = int(body["meta"]["results"]["total"])
                total_declared += year_total
            rows = body.get("results") or []
            if not rows:
                break
            for row in rows:
                k = str(row.get("k_number") or "").strip().upper()
                if not k:
                    continue
                records[k] = {
                    "decision_date": row.get("decision_date"),
                    "device_name": (row.get("device_name") or "").strip()[:160] or None,
                    "applicant": (row.get("applicant") or "").strip()[:160] or None,
                    "product_code": (row.get("product_code") or "").strip()[:24] or None,
                    "date_received": row.get("date_received"),
                    "decision_code": row.get("decision_code"),
                    "statement_or_summary": row.get("statement_or_summary"),
                }
            skip += PAGE
            if skip >= year_total:
                break
        if page_number % 20 == 0:
            elapsed = time.monotonic() - started
            print(f"  page {page_number} · {len(records):,} records · {elapsed:.0f}s")

    return _write(out, records, total_declared, f)


def _write(out: Path, records: dict[str, dict[str, object]], total_declared: int,
           f: PoliteFetcher) -> int:
    out.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "source": ENDPOINT,
        "window": f"decision_date:[{FIRST_YEAR}-01-01+TO+{LAST_YEAR}-12-31]",
        "total_declared": total_declared,
        "records": records,
    }
    out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    size = out.stat().st_size
    print()
    print(f"  wrote {out}  {size / 1024 / 1024:.2f} MB  ·  {len(records):,} records  "
          f"(API declared {total_declared:,})")
    print(f"  requests: {f.stats['requests']} · retries: {f.stats['retries']} · failures: {f.stats['failures']}")
    return 0


def check(path: Path) -> int:
    if not path.exists():
        print(f"  {path} does not exist")
        return 1
    payload = json.loads(path.read_text(encoding="utf-8"))
    records = payload.get("records") or {}
    print(f"  {path}")
    print(f"    generated_at: {payload.get('generated_at')}")
    print(f"    records: {len(records):,}  (declared total {payload.get('total_declared'):,})")
    by_year: dict[str, int] = {}
    for v in records.values():
        d = str(v.get("decision_date") or "")
        if len(d) >= 4:
            by_year[d[:4]] = by_year.get(d[:4], 0) + 1
    print("    by decision year:")
    for year in sorted(by_year)[-8:]:
        print(f"      {year}  {by_year[year]:>7,}")
    with_summary = sum(1 for v in records.values() if v.get("statement_or_summary"))
    print(f"    statement_or_summary present: {with_summary:,}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--max-pages", type=int, default=None,
                        help="stop after this many pages (each page is 999 records)")
    parser.add_argument("--check", action="store_true", help="read the file back and report; fetch nothing")
    args = parser.parse_args()
    out = Path(args.out)
    if args.check:
        return check(out)
    return fetch(out, args.max_pages)


if __name__ == "__main__":
    raise SystemExit(main())
