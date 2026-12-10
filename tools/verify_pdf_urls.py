"""Ask the FDA host whether each derived 510(k) PDF URL exists, and record the answer.

Why this is a separate tool and not a render-time call
------------------------------------------------------
A page render must not make network requests: the reader waits for them, and one slow host costs every
page. So the check runs here, on a schedule, and the page reads the recorded answer.

What it records
---------------
`pdf_link_check` (see `fda_documents.SCHEMA`):

* `http_status` — the real code. **`0` is reserved for "the request itself failed"** (DNS, timeout, TLS,
  connection reset). Recording a network failure as 404 would turn "we could not ask" into "it is not
  there", which is the exact substitution this project forbids.
* `content_bytes` and `content_type` — a 200 that is not a PDF is still not a document; the page says so.

Usage
-----
    python tools/verify_pdf_urls.py --db /srv/medradar/reference_slim.db --limit 200
    python tools/verify_pdf_urls.py --db ... --all --sleep 0.3
    python tools/verify_pdf_urls.py --db ... --summary

`--all` walks every distinct K number in `udi_premarket` that has no fresh row yet, so the job is
resumable: stop it, start it again, and it continues where it left off.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parents[1]))

from medradar.radar import fda_documents  # noqa: E402
from medradar.radar.documents import derive_510k_pdf_url  # noqa: E402

UA = "medradar-pdf-link-check/1 (+https://medradar.icu)"


def _pending(db: str, limit: int, fresh_days: int, order: str = "newest") -> list[str]:
    """Distinct K numbers from the register with no fresh check row.

    Round 718b. **The first version had no ORDER BY, and the first 60 rows it returned were all
    K000xxx** — the year-2000 prefix, which is exactly the cohort FDA never posted. It recorded 60/60
    404 and looked like the URL rule was broken, while a random 24-sample of the same population had
    resolved 21. The rule was fine; the sample was a sorted prefix.

    `newest` (default) checks the modern cohort first, because that is what the device pages actually
    show. `random` exists so a measured rate is not a rate about one decade.
    """
    # Round 718c. **Lexicographic DESC put 1999 first**: `K99xxxx` sorts above `K26xxxx`, so both the
    # 60-row and the 150-row run measured only the 1990s cohort, where FDA posted almost nothing.
    # Order by the numeric year instead.
    if order == "newest":
        # Round 718d. **Three attempts at this order, all wrong in the same direction.** The K number is
        # YYNNNN: sorting by the whole number puts 1999 (994388) above 2026 (263827), and sorting by
        # YY puts it above too, because 99 > 26. The year needs the century: 76-99 is 1976-1999 and
        # 00-26 is 2000-2026.
        clause = (
            "ORDER BY CASE WHEN CAST(SUBSTR(UPPER(submission_number),2,2) AS INTEGER) >= 76"
            " THEN 1900 + CAST(SUBSTR(UPPER(submission_number),2,2) AS INTEGER)"
            " ELSE 2000 + CAST(SUBSTR(UPPER(submission_number),2,2) AS INTEGER) END DESC,"
            " CAST(SUBSTR(UPPER(submission_number),4) AS INTEGER) DESC"
        )
    elif order == "random":
        clause = "ORDER BY RANDOM()"
    else:
        clause = ""
    con = sqlite3.connect(db, timeout=60)
    rows = con.execute(
        "SELECT DISTINCT UPPER(submission_number) FROM udi_premarket"
        f" WHERE submission_number LIKE 'K%' {clause}"
    ).fetchall()
    con.close()
    ref = fda_documents.connect(db)
    try:
        index = fda_documents.link_index(ref)
    finally:
        ref.close()
    cutoff = time.time() - fresh_days * 86400
    out = []
    for (value,) in rows:
        entry = index.get(value)
        if entry and entry.get("checked_at"):
            try:
                stamp = time.mktime(time.strptime(str(entry["checked_at"])[:19], "%Y-%m-%dT%H:%M:%S"))
            except ValueError:
                stamp = 0.0
            if stamp >= cutoff:
                continue
        out.append(value)
        if len(out) >= limit:
            break
    return out


def _probe(url: str, timeout: float) -> tuple[int, int | None, str | None, str | None]:
    """Return (status, bytes, content_type, note). status 0 means the request failed, not a 404."""
    request = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310 - public host
            data = response.read()
            return (response.status, len(data), response.headers.get("Content-Type"),
                    None if data[:4] == b"%PDF" else "200 but the payload is not a PDF")
    except urllib.error.HTTPError as error:
        return (int(error.code), None, error.headers.get("Content-Type") if error.headers else None,
                None)
    except Exception as error:  # noqa: BLE001 - recorded as a request failure, never as absence
        return (0, None, None, f"{type(error).__name__}: {error}"[:160])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--db", required=True, help="reference_slim.db (pdf_link_check lives here)")
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--all", action="store_true", help="every unchecked K number, not just --limit")
    parser.add_argument("--sleep", type=float, default=0.4, help="seconds between requests")
    parser.add_argument("--timeout", type=float, default=45.0)
    parser.add_argument("--fresh-days", type=int, default=30, help="re-check older than this")
    parser.add_argument("--order", choices=("newest", "random", "none"), default="newest",
                        help="which cohort to check first")
    parser.add_argument("--summary", action="store_true", help="print the recorded distribution")
    args = parser.parse_args(argv)

    con = fda_documents.connect(args.db)
    con.row_factory = sqlite3.Row
    try:
        if args.summary:
            rows = con.execute(
                "SELECT http_status, COUNT(*) n FROM pdf_link_check GROUP BY 1 ORDER BY 2 DESC").fetchall()
            total = sum(int(r["n"]) for r in rows)
            print(f"  pdf_link_check 共 {total:,} 行")
            for row in rows:
                label = "请求失败（0，不是 404）" if int(row["http_status"]) == 0 else ""
                print(f"     status {int(row['http_status']):>4}  {int(row['n']):>7,}  {label}")
            if total:
                ok = sum(int(r["n"]) for r in rows if int(r["http_status"]) == 200)
                print(f"  可打开率: {ok / total:.1%}")
            return 0

        targets = _pending(args.db, 10**9 if args.all else args.limit, args.fresh_days, args.order)
        print(f"  待核验 {len(targets):,} 个 K 号", flush=True)
        counts: dict[int, int] = {}
        for index, k_number in enumerate(targets, 1):
            url = derive_510k_pdf_url(k_number)
            if not url:
                continue
            status, size, ctype, note = _probe(url, args.timeout)
            fda_documents.record_link_check(con, k_number=k_number, url=url, http_status=status,
                                            content_bytes=size, content_type=ctype, note=note)
            con.commit()
            counts[status] = counts.get(status, 0) + 1
            if index % 50 == 0 or index == len(targets):
                done = sum(counts.values())
                ok = counts.get(200, 0)
                print(f"  {done:>6}/{len(targets)} · 200={ok} · "
                      f"{'/' .join(f'{k}:{v}' for k, v in sorted(counts.items()) if k != 200)}",
                      flush=True)
            time.sleep(max(0.0, args.sleep))
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
