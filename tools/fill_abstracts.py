#!/usr/bin/env python3
"""Fill abstracts for records whose full text we could not get.

    python3 tools/fill_abstracts.py --radar-dir /srv/medradar/data/radar
    python3 tools/fill_abstracts.py --limit 20 --dry-run
    python3 tools/fill_abstracts.py --summary

Reads the bodyless cache (285 records on 2026-11-30: 137 rate-limited, 86 failed, 62 with no body in the JATS) and asks
Europe PMC or bioRxiv/medRxiv for the abstract. Writes `paper_abstracts.json` beside the cache.

What this does **not** do: it does not turn a record into a paper. An abstract is the authors' summary; the page labels
it 摘要级（降级）and never claims it is the full text. A record with no abstract stays in the "no text" list with its
original reason.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from medradar.radar import paper_abstract  # noqa: E402 - after the path insert

DEFAULT_RADAR = "/srv/medradar/data/radar"


def load_bodyless(radar_dir: Path) -> list[dict]:
    path = radar_dir / "bodyless.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = data.get("rows") if isinstance(data, dict) else data
    return [row for row in (rows or []) if isinstance(row, dict)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default=DEFAULT_RADAR)
    parser.add_argument("--limit", type=int, default=0, help="stop after N fetches (0 = all)")
    parser.add_argument("--pause", type=float, default=0.6, help="seconds between requests")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--summary", action="store_true")
    # Round 79: an absence is a claim with a date. Without this flag the loop skips every record already marked
    # "the source has none", so that claim could never be re-examined - a permanent assertion about a moving source.
    # Round 96: one line of JSON at the end, so the nightly records numbers instead of parsing prose. The degradation
    # rate is a metric only if it is measured every night.
    parser.add_argument("--json-summary", action="store_true",
                        help="print one JSON object with the totals the nightly records")
    parser.add_argument("--recheck-absent", type=int, default=0,
                        help="re-ask N records whose 'no abstract' marker is older than --absent-age-days")
    parser.add_argument("--absent-age-days", type=float, default=7.0,
                        help="how old an absence marker must be before --recheck-absent touches it")
    args = parser.parse_args()

    radar_dir = Path(args.radar_dir)
    cache = paper_abstract.load(radar_dir)
    rows = load_bodyless(radar_dir)
    if not rows:
        print(f"  no bodyless cache at {radar_dir}/bodyless.json")
        return 2

    if args.summary:
        have = sum(1 for row in rows
                   if paper_abstract.lookup(cache, identifier=row.get("identifier", ""),
                                            doi=row.get("doi", "")))
        print(f"  {len(rows)} 条无正文记录，{have} 条已有摘要（{have * 100 // max(len(rows), 1)}%）")
        by_source: dict[str, int] = {}
        for row in rows:
            entry = paper_abstract.lookup(cache, identifier=row.get("identifier", ""), doi=row.get("doi", ""))
            if entry:
                by_source[str(entry.get("source"))] = by_source.get(str(entry.get("source")), 0) + 1
        print(f"  来源分布: {by_source}")
        return 0

    fetched = missed = absent = 0
    rechecked = 0
    recovered = 0
    started = time.time()
    for row in rows:
        identifier = str(row.get("identifier") or "").strip()
        doi = str(row.get("doi") or "").strip()
        server = str(row.get("server") or "").strip()
        already = paper_abstract.lookup(cache, identifier=identifier, doi=doi)
        if already:
            continue
        prior_absent = paper_abstract.lookup_absent(cache, identifier=identifier, doi=doi)
        rechecking = False
        if prior_absent:
            if not args.recheck_absent or rechecked >= args.recheck_absent:
                continue
            stamp = str(prior_absent.get("fetched_at") or "")[:10]
            try:
                age_days = (time.time() - float(prior_absent.get("fetched_at_epoch") or 0)) / 86400.0
            except (TypeError, ValueError):
                age_days = 1e9
            if age_days < args.absent_age_days:
                continue
            rechecking = True
            rechecked += 1
        if args.limit and fetched + missed >= args.limit:
            break
        if args.dry_run:
            print(f"  would fetch: {identifier or doi}  ({row.get('status')})")
            continue
        entry = paper_abstract.fetch(identifier, doi=doi, server=server)
        if entry:
            entry["fetched_at_epoch"] = time.time()
            cache[identifier or doi] = entry
            if entry.get("no_abstract"):
                # Asked and answered: the source has nothing. Recorded so the page can say "源方没有摘要（查过）"
                # instead of implying our own fetch failed.
                absent += 1
                if rechecking:
                    # Round 79: the marker records that it was re-examined and when, so an absence is a dated claim.
                    entry["rechecked_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
                    entry["rechecks"] = int((prior_absent or {}).get("rechecks") or 0) + 1
                    cache[identifier or doi] = entry
                print(f'  无摘要  {identifier or doi}  {entry.get("absent_reason")}'
                      + ("（复核）" if rechecking else ""))
            else:
                fetched += 1
                if rechecking:
                    recovered += 1
                print(f'  ok    {identifier or doi}  {entry["chars"]} 字符  {entry["source"]}'
                      + ("（复核救回）" if rechecking else ""))
        else:
            missed += 1
            print(f"  miss  {identifier or doi}  ({row.get('status')})")
        # Save as we go. Measured 2026-11-30: a 118-record run took longer than the caller's patience and was killed -
        # and because the cache was written only at the end, every answer was lost. Ten records is a few seconds of work
        # to lose instead of ten minutes.
        if (fetched + absent + missed) % 10 == 0:
            paper_abstract.save(radar_dir, cache)
        time.sleep(max(args.pause, 0.0))

    if not args.dry_run and (fetched or absent or missed or rechecked):
        path = paper_abstract.save(radar_dir, cache)
        print(f"  wrote {path}  (+{fetched} 摘要, {absent} 源方无摘要, {missed} 未取到, "
              f"{time.time() - started:.0f}s)")
    # Round 125: an absence is a claim with a date, and the date needs a record. This appends one row per run that actually
    # re-checked something, so `/preprints` can print 「上次复核：N 条、救回 M 条、某日」 instead of a bare count that could be a
    # year old. Written to its own file - the nightly ledger records steps, not batches.
    if rechecked and not args.dry_run:
        try:
            log = Path(args.radar_dir).expanduser() / "recheck_log.jsonl"
            row = {"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                   "asked": int(rechecked), "recovered": int(recovered),
                   "still_absent": int(max(0, rechecked - recovered)),
                   "age_days": int(args.absent_age_days)}
            with log.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        except OSError as error:  # noqa: BLE001 - a missing log must not fail the run
            print(f"  记不下复核日志：{error}", file=sys.stderr)

    if rechecked:
        # Round 79: an absence was re-examined, and this says how it went instead of leaving the claim standing forever.
        print(f"  复核 {rechecked} 条旧的无摘要标记：救回 {recovered} 条，其余仍是源方无摘要")

    if args.json_summary:
        # Totals as they stand *after* this run, plus what this run did. `retryable` is the number the page calls 「会重试」:
        # rate-limited and failed records with no abstract yet - the population a night can still rescue.
        with_abstract = 0
        absent_marked = 0
        retryable = 0
        for row in rows:
            ident, doi, status = row.get("identifier", ""), row.get("doi", ""), str(row.get("status") or "")
            if paper_abstract.lookup(cache, identifier=ident, doi=doi):
                with_abstract += 1
            elif paper_abstract.lookup_absent(cache, identifier=ident, doi=doi):
                absent_marked += 1
            elif status in ("rate_limited_block", "failed"):
                retryable += 1
        # Round 108: which source this batch's abstracts came from. A batch that adds 10 records is not one fact if nine came
        # from the preprint server and one from the fallback index.
        by_source: dict[str, int] = {}
        for row in rows:
            found = paper_abstract.lookup(cache, identifier=row.get("identifier", ""), doi=row.get("doi", ""))
            if found:
                key = str(found.get("source") or "unknown")
                by_source[key] = by_source.get(key, 0) + 1
        print(json.dumps({
            "by_source": dict(sorted(by_source.items(), key=lambda kv: -kv[1])),
            "records": len(rows),
            "with_abstract": with_abstract,
            "absent_at_source": absent_marked,
            "retryable": retryable,
            "abstracts": fetched,
            "new_absent": absent,
            "missed": missed,
            "rechecked": rechecked,
            "recovered": recovered,
        }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
