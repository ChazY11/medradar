"""Load clinical trials for a set of sponsors, then report what is queryable.

    python tools/trials.py --sponsor "Medtronic" --sponsor "Stryker"
    python tools/trials.py --top-companies 20          # derive sponsors from the register
    python tools/trials.py --summary
    python tools/trials.py --whois "Medtronic"

No credential, no registration. Measured against the live registry: 200 from the production
host, ``totalCount`` 1,677 for Medtronic, and each record carries the device names under study.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from medradar.radar.reference import UdiReference
from medradar.radar.trials import import_trials, trials_for_sponsor, trials_summary

DEFAULT_REFERENCE = "/srv/medradar/reference_slim.db"
#: Words that start a company name but do not identify the group.
#:
#: Round 197. Measured: `COLLEGE` (from 「COLLEGE PARK INDUSTRIES」) is reported by the registry as **13,919** trials, `SMITH` 302, `ORTHO`
#: 323, `SURGICAL` 590, `SPINAL` 172 - and 950 of the 2,656 stored studies were matched **only** by terms like these, so they belong to no
#: company. `_SKIP` was a hand-list of seven words that missed all of them. It now imports the same set the reader-facing page uses, so the
#: selection code and the disclosure cannot drift apart.
from medradar.radar.trials import GENERIC_QUERY_KEYS as _GENERIC_FROM_RADAR

_SKIP = {"THE", "UNITED", "ADVANCED", "GLOBAL", "INTEGRA"} | set(_GENERIC_FROM_RADAR)


def group_tokens(reference, limit: int) -> list[str]:
    """The most common first tokens of the biggest labelers.

    Registry sponsors are subsidiaries ("Medtronic - MITG"), so querying a full UDI legal name
    usually returns nothing. The group token is what the registry actually indexes.
    """
    rows = reference.conn.execute(
        "SELECT company_name FROM udi_company ORDER BY device_count DESC LIMIT ?",
        (max(limit * 5, 100),),
    ).fetchall()
    counts: dict[str, int] = {}
    for (name,) in rows:
        tokens = [token.strip(".,") for token in str(name or "").split()]
        tokens = [token for token in tokens if token and token not in {"&", "AND", "+"}]
        if not tokens:
            continue
        first = tokens[0].upper()
        if len(first) < 5:
            continue
        # Round 197: a generic first word is not the group name. 「SMITH & NEPHEW」 is a company; 「SMITH」 is a surname that the registry
        # matches 302 trials for, most of them other people's. When the first word is generic, the term becomes the first **two** words -
        # 「SMITH NEPHEW」, 「COLLEGE PARK」, 「ORTHO DEVELOPMENT」 - which is still a phrase the registry indexes and is not a category.
        if first in _SKIP:
            if len(tokens) < 2:
                continue
            second = tokens[1].upper()
            if len(second) < 3:
                continue
            first = f"{first} {second}"
        counts[first] = counts.get(first, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: -kv[1])
    return [token for token, _ in ordered[:limit]]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default=DEFAULT_REFERENCE)
    parser.add_argument("--sponsor", action="append", default=[],
                        help="sponsor string to query; repeatable")
    parser.add_argument("--top-companies", type=int, default=0,
                        help="also derive group tokens from the biggest labelers")
    parser.add_argument("--max-pages", type=int, default=3)
    parser.add_argument("--page-size", type=int, default=100)
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--whois", help="count trials for one sponsor")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args()

    reference_path = Path(args.reference)
    if not reference_path.exists():
        print(f"reference store not found: {reference_path}", file=sys.stderr)
        return 2

    store = UdiReference(str(reference_path))
    try:
        sponsors = list(args.sponsor)
        if args.top_companies:
            sponsors.extend(group_tokens(store, args.top_companies))
        sponsors = list(dict.fromkeys(s for s in sponsors if s.strip()))

        if sponsors:
            def progress(stats):
                print(f"  {stats.sponsors} sponsors · {stats.requests} requests · "
                      f"{stats.rows_written:,} rows · errors {len(stats.errors)}", flush=True)
            stats = import_trials(store, sponsors, page_size=args.page_size,
                                  max_pages=args.max_pages, progress=progress)
            print(json.dumps(stats.summary(), ensure_ascii=False, indent=2))

        if args.summary or not (sponsors or args.whois):
            print("tables:", json.dumps(trials_summary(store), ensure_ascii=False))
        if args.whois:
            print(json.dumps(trials_for_sponsor(store, args.whois, limit=args.limit),
                             ensure_ascii=False, indent=2))
    finally:
        store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
