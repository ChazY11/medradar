"""Fill the patent tables from Google Patents while the EPO account is under review.

    python3 tools/google_patents.py --assignee Medtronic --pages 3
    python3 tools/google_patents.py --top-companies 40 --pages 2
    python3 tools/google_patents.py --probe          # one request, print the shape

No credential is needed. EPO OPS stays the durable source (``tools/ops_patents.py``); both write
the same two tables, so a device answers the patent section regardless of which lane filled it.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from medradar.radar.http import HostPolicy, PoliteFetcher
from medradar.radar.patents_bulk import _norm as _norm_name
from medradar.radar.patents_bulk import bulk_summary
from medradar.radar.patents_google import (MAX_PAGES, GooglePatentsClient,
                                           GooglePatentsError, import_assignee, parse)
from medradar.radar.reference import UdiReference

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
USER_AGENT = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/131.0.0.0 Safari/537.36")
#: This is an undocumented internal endpoint, so it is treated as a guest: one request every two
#: seconds is slower than a person clicking through the same pages.
GOOGLE_POLICY = HostPolicy(requests_per_second=0.5, timeout_seconds=45.0, max_attempts=2,
                           backoff_base_seconds=5.0)


def covered_assignees(reference) -> set[str]:
    """Normalised applicant names that already have at least one row.

    Without this, every run of --top-companies re-fetches the same twelve companies and the table
    stops growing at whatever one batch produced. Measured: 12 companies filled 263 patents; the
    store has 12,537 labelers, so progress means skipping what is done.
    """
    try:
        rows = reference.conn.execute(
            "SELECT DISTINCT organization_norm FROM bulk_patent_assignee "
            "WHERE COALESCE(assignee_type, 'applicant') <> 'query_matched'").fetchall()
    except Exception:  # noqa: BLE001 - an absent table means nothing is covered yet
        return set()
    return {str(row[0]) for row in rows if row[0]}


def top_assignees(reference, limit: int, *, prefer: tuple[str, ...] = ()) -> list[str]:
    """Companies worth spending a patent request on, ranked by clearances then devices.

    Device count alone is the wrong ranking. The three largest UDI labelers on this store are
    distributors and repackagers - Cardinal Health 200 at 383,755 devices holds one clearance,
    MEDLINE at 252,243 holds nine - so "top by devices" spends the whole budget on companies that do
    not file patents about products they did not develop. A clearance count is a proxy for actually
    putting devices through the regulator, which is what a patent portfolio follows.

    Falls back to devices for companies with no premarket record at all, so a labeler that only
    registers still gets a chance.

    **Round 336 (audit 5/20): the ranking buries every group that files through many DUNS.** The
    `clearances` figure is `COUNT(DISTINCT submission_number)` per `labeler_duns`, so a group whose
    submissions span dozens of legal entities scores low on each of them. Measured 2026-12-05, the best
    entity of each of the ten groups, against 12,537 rows in `udi_company`:

        Biomet Orthopedics                137 clearances     rank    2
        MEDTRONIC SOFAMOR DANEK           121                rank    3
        Howmedica Osteonics                42                rank   14
        DEPUY SPINE                       26                rank   27
        Highridge Medical                   8                rank  123
        Siemens Healthcare Diagnostics       7                rank  170
        BECTON, DICKINSON AND COMPANY       5                rank  236
        ABBOTT MOLECULAR                    4                rank  313
        BAXTER HEALTHCARE                   1                rank  959
        BOSTON SCIENTIFIC CORPORATION       0                rank 1726

    The nightly asks for `top_companies * 25` names - with the window at one company that is **25** - so
    碧迪 / 雅培 / 百特 / 西门子医疗 / GE 医疗 and 波士顿科学 were never in the queue at all. Their patent
    column could not fill however long the lane ran, which is not a data gap: it is a queue that never
    knocked.

    `prefer` puts the named groups' entities in front of the ranking. It is the product's stated focus
    and it is the only way the ten get a turn while the window is narrow.
    """
    rows = reference.conn.execute(
        """
        SELECT c.company_name,
               COALESCE(p.clearances, 0) AS clearances,
               c.device_count
          FROM udi_company c
          LEFT JOIN (SELECT labeler_duns, COUNT(DISTINCT submission_number) AS clearances
                       FROM udi_premarket GROUP BY labeler_duns) p
                 ON p.labeler_duns = c.labeler_duns
         ORDER BY clearances DESC, c.device_count DESC
         LIMIT ?
        """,
        (max(1, limit),)).fetchall()
    ordered = [str(row[0]) for row in rows if row[0]]
    if not prefer:
        return ordered
    needles = tuple(str(pattern).strip("%").upper() for pattern in prefer if str(pattern).strip("%"))
    if not needles:
        return ordered
    # Ask the same ordering for every company, then take **one per pattern before any pattern gets a second**.
    # The first version took the first 25 matching names in ranking order and still missed four groups: 美敦力
    # and 强生 between them own enough high-clearance entities to fill a 25-name window on their own, and
    # 波士顿科学's best entity ranks 1,726 because its submissions split across DUNS. Measured after round-robin:
    # 10 of 10 groups present instead of 6.
    everyone = reference.conn.execute(
        """
        SELECT c.company_name
          FROM udi_company c
          LEFT JOIN (SELECT labeler_duns, COUNT(DISTINCT submission_number) AS clearances
                       FROM udi_premarket GROUP BY labeler_duns) p
                 ON p.labeler_duns = c.labeler_duns
         ORDER BY COALESCE(p.clearances, 0) DESC, c.device_count DESC
        """).fetchall()
    names = [str(row[0]) for row in everyone if row[0]]
    buckets: dict[str, list[str]] = {needle: [] for needle in needles}
    for name in names:
        upper = name.upper()
        for needle in needles:
            if needle in upper:
                buckets[needle].append(name)
                break
    first: list[str] = []
    depth = 0
    while len(first) < max(1, limit):
        added = False
        for needle in needles:
            bucket = buckets[needle]
            if depth < len(bucket):
                candidate = bucket[depth]
                if candidate not in first:
                    first.append(candidate)
                added = True
                if len(first) >= max(1, limit):
                    break
        if not added:
            break
        depth += 1
    seen = set(first)
    return first + [name for name in ordered if name not in seen][:max(0, limit - len(first))]


def cooldown_map(store: Any, *, hours: float | None = None) -> dict[str, dict[str, Any]]:
    """Thin wrapper: the rule lives in `patent_status.cooldown`, so the page and the fetcher cannot disagree."""
    from medradar.radar.patent_status import cooldown

    return cooldown(store, hours=hours)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--assignee", action="append", default=[])
    parser.add_argument("--top-companies", type=int, default=0)
    parser.add_argument("--pages", type=int, default=1,
                        help=f"10 hits per page, hard ceiling {MAX_PAGES} pages")
    parser.add_argument("--country", default="", help="optional country filter, e.g. US")
    parser.add_argument("--probe", action="store_true",
                        help="issue one request for --assignee and print the parsed shape")
    parser.add_argument("--cooldown-hours", type=float, default=None,
                        help="fixed window instead of the backoff ladder (0 disables skipping entirely); "
                             "omitting it uses patent_status.BACKOFF_SCHEDULE, which is what the page reports")
    parser.add_argument("--stop-after-failures", type=int, default=0,
                        help="abort the batch after this many consecutive source failures; "
                             "measured: 8 companies 503'd in 60 s while the source was closed")
    parser.add_argument("--summary", action="store_true")
    # Round 97: a request budget, so a night is bounded by what the source tolerates rather than by a page count that
    # happens to be in the script. Measured 2026-11-30: 26 page requests succeeded, then the source answered 503 to every
    # name including ones that had just worked.
    parser.add_argument("--max-requests", type=int, default=26,
                        help="stop before this many page requests have been issued (default 26)")
    parser.add_argument("--budget-report", action="store_true",
                        help="print one JSON line with requests used, companies tried, blocked and net")
    parser.add_argument("--skip-covered", action="store_true",
                        help="skip companies that already have applicant rows, so a batch advances")
    parser.add_argument("--prefer-groups", action="store_true",
                        help="put the ten groups' entities ahead of the ranking; their submissions span "
                             "many DUNS, so the per-entity ranking puts six of them out of a 25-name window")
    args = parser.parse_args()

    fetcher = PoliteFetcher(user_agent=USER_AGENT,
                            policies={"patents.google.com": GOOGLE_POLICY}, max_requests=2_000)
    client = GooglePatentsClient(fetcher)

    if args.probe:
        name = (args.assignee or ["Medtronic"])[0]
        try:
            payload = client.search(name, page=0, country=args.country)
            total, hits = parse(payload)
        except GooglePatentsError as error:
            print(f"probe failed: {error}", file=sys.stderr)
            return 4
        print(json.dumps({"assignee": name, "total": total, "page_hits": len(hits),
                          "first": hits[0].to_dict() if hits else None},
                         ensure_ascii=False, indent=2))
        return 0

    reference_path = Path(args.reference)
    if not reference_path.exists():
        print(f"reference store not found: {reference_path}", file=sys.stderr)
        return 2

    store = UdiReference(str(reference_path))
    try:
        assignees = list(args.assignee)
        if args.top_companies:
            # Ask for more than the batch size so that skipping already-covered names still leaves
            # a full batch of new work.
            # Round 77: the pool has to be much wider than the batch. Measured: with a pool of 8 (top × 4), one covered
            # company plus two in cooldown left the night with almost nothing - and a single bad night puts the busiest
            # names into a 12-hour ladder, so the next night inherits the same blocked pool. The register holds 12,537
            # companies; asking for 25× the batch costs one query and lets the night fall through to the next names.
            wanted = args.top_companies * (25 if args.skip_covered else 1)
            # Round 336 (audit 5/20). **The ten groups are the product's stated focus and the ranking buries
            # six of them** - measured, their best entities sit at ranks 123 to 1,726 of 12,537 while the
            # nightly window is 25 names. `--prefer-groups` puts their entities in front of the ranking, so a
            # narrow window still knocks on them. Opt-in, because it changes what the lane spends requests on.
            prefer: tuple[str, ...] = ()
            if getattr(args, "prefer_groups", False):
                try:
                    from medradar.radar import groups as _pg

                    prefer = tuple(pattern for g in _pg.GROUPS for pattern in g.entity_patterns)
                except Exception:  # noqa: BLE001 - no preference is the old behaviour, not a crash
                    prefer = ()
            assignees.extend(top_assignees(store, wanted, prefer=prefer))
        assignees = list(dict.fromkeys(a for a in assignees if a.strip()))
        if args.skip_covered:
            covered = covered_assignees(store)
            before = len(assignees)
            assignees = [a for a in assignees if _norm_name(a) not in covered]
            print(f"skipped {before - len(assignees)} covered companies", file=sys.stderr)
        # Round 54: a company whose last attempt failed is not retried immediately. Measured 2026-11-30: the same four
        # names failed at 02:30 and again at 14:09 - two batches, eight wasted requests, the same 503 each time. The
        # record already exists in `patent_fetch_attempt`, so the cooldown is derived from evidence rather than a new
        # table, and the skip says when the name becomes eligible again.
        cooling = cooldown_map(store, hours=args.cooldown_hours)
        if cooling:
            blocked = [name for name in assignees if _norm_name(name) in cooling]
            if blocked:
                soonest = min(cooling[_norm_name(name)]["retry_at"] for name in blocked)
                print(f"skipped {len(blocked)} companies in cooldown "
                      f"(soonest eligible {soonest})", file=sys.stderr)
            assignees = [name for name in assignees if _norm_name(name) not in cooling]
        # Round 77: the batch size is applied **after** both filters, not before. Measured tonight: the slice ran first,
        # so the two names it kept were both in cooldown and the night fetched nothing - widening the pool changed nothing
        # because the slice had already thrown the spare names away.
        if args.top_companies:
            assignees = assignees[:max(1, args.top_companies)]
        failures: list[str] = []
        # Round 97: the budget is the unit of the night. Requests are counted as pages actually asked for, so
        # "net per request" becomes measurable instead of a page-count that means different things per company.
        requests_used = 0
        companies_done = 0
        net_total = 0
        budget_hit = False
        def _applicant_total() -> int:
            """Rows actually attributable as applicants - the only number the coverage claim may move."""
            try:
                return int(store.conn.execute(
                    "SELECT COUNT(*) FROM bulk_patent_assignee"
                    " WHERE COALESCE(assignee_type,'applicant') <> 'query_matched'").fetchone()[0] or 0)
            except Exception:  # noqa: BLE001 - unreadable is not zero
                return -1

        for name in assignees:
            if requests_used >= args.max_requests:
                print(f"  budget reached: {requests_used} requests, stopping", file=sys.stderr)
                budget_hit = True
                break
            before = _applicant_total()
            try:
                result = import_assignee(store, name, client=client, pages=args.pages,
                                        country=args.country)
            except Exception as error:  # noqa: BLE001 - one bad name must not stop a batch
                failures.append(f"{type(error).__name__}: {error}")
                print(f"  {name}: {type(error).__name__}: {error}", file=sys.stderr)
                # Per company, with the HTTP status, so the page can show which names were refused and how. The batch
                # row alone said "2 家被拒" and left the reader unable to tell a blocked source from a bad name.
                try:
                    from medradar.radar.patent_status import record_fetch

                    text = str(error)
                    code = 0
                    for token in text.split():
                        if token.isdigit() and len(token) == 3:
                            code = int(token)
                            break
                    record_fetch(store, name, ok=False, http_status=code,
                                 reason=f"{type(error).__name__}: {text}"[:200])
                except Exception:  # noqa: BLE001 - recording must never fail the batch
                    pass
                # A closed window refuses every company alike. Measured: four consecutive rounds of
                # three companies failed 12/12 while the window was shut, and the batch spent a
                # minute on each round to learn the same thing once per name.
                requests_used += max(1, int(args.pages))
                if args.stop_after_failures and len(failures) >= args.stop_after_failures:
                    print(f"  stopping after {len(failures)} consecutive source failures",
                          file=sys.stderr)
                    break
                continue
            # Round 73: `rows_written` counts writes, and a write of a patent we already hold changes nothing. Measured:
            # 12 pages reported 120 written while the table grew by 39. Both numbers now travel, because the page's
            # coverage claim may only move with the net.
            requests_used += max(1, int(args.pages))
            companies_done += 1
            after = _applicant_total()
            result["net_applicant_rows"] = (after - before) if (before >= 0 and after >= 0) else None
            # Round 142: `applicant_rows` counts rows whose **recorded applicant** was captured - and that applicant is often not the
            # company that was searched for. Measured on 2026-12-01: a "Biomet" query wrote 10 applicant rows and every one named
            # another company (ZIMMER BIOMET SPINE, Mallinckrodt), while Biomet itself still held 120 query-matches and no applicant
            # records. I read that line as "Biomet contributed 10" and had to check the database to find out I was wrong, which is
            # the definition of a misleading label.
            result["applicant_rows_note"] = ("recorded applicant, not necessarily this company")
            net_total += int(result["net_applicant_rows"] or 0)
            print(json.dumps(result, ensure_ascii=False), file=sys.stderr)
            try:
                from medradar.radar.patent_status import record_fetch, record_total

                record_fetch(store, name, ok=True)
                # Audit round 3/20. **The denominator was computed and thrown away.** `import_assignee` returns
                # `total_reported` (measured: 125,037 for Boston Scientific) and nothing wrote it down, so the
                # group page's 「源上自报」 column could never fill and its 「已落库」 column read a table with two
                # rows in it. The deployed line records it as round 71; this port is that fix arriving late.
                record_total(
                    store, name,
                    reported=int(result.get("total_reported") or 0),
                    fetched=int(result.get("rows_written") or 0))
            except Exception:  # noqa: BLE001
                pass
        # Record the attempt even when every company failed. Measured: eight companies returned 503
        # every night for a week and nothing anywhere said so - the only evidence was a journal line
        # nobody reads, while /sources kept showing a coverage number that could not move.
        try:
            from medradar.radar.patent_status import record_attempt

            record_attempt(store, attempted=len(assignees), failed=len(failures),
                           detail=(failures[0] if failures else ""))
        except Exception:  # noqa: BLE001 - recording must never fail the batch
            pass
        if args.summary or not assignees:
            print("tables:", json.dumps(bulk_summary(store), ensure_ascii=False))
        if args.budget_report:
            # One line, machine-readable: the nightly records net against requests rather than against a page count.
            print("budget:", json.dumps({
                "requests": requests_used,
                "companies": companies_done,
                "attempted": len(assignees),
                "blocked": len(failures),
                "budget_hit": bool(budget_hit),
                "net_applicant_rows": net_total,
            }, ensure_ascii=False))
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
