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
    started = time.time()
    for row in rows:
        identifier = str(row.get("identifier") or "").strip()
        doi = str(row.get("doi") or "").strip()
        server = str(row.get("server") or "").strip()
        if (paper_abstract.lookup(cache, identifier=identifier, doi=doi)
                or paper_abstract.lookup_absent(cache, identifier=identifier, doi=doi)):
            continue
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
                print(f'  无摘要  {identifier or doi}  {entry.get("absent_reason")}')
            else:
                fetched += 1
                print(f'  ok    {identifier or doi}  {entry["chars"]} 字符  {entry["source"]}')
        else:
            missed += 1
            print(f"  miss  {identifier or doi}  ({row.get('status')})")
        # Save as we go. Measured 2026-11-30: a 118-record run took longer than the caller's patience and was killed -
        # and because the cache was written only at the end, every answer was lost. Ten records is a few seconds of work
        # to lose instead of ten minutes.
        if (fetched + absent + missed) % 10 == 0:
            paper_abstract.save(radar_dir, cache)
        time.sleep(max(args.pause, 0.0))

    if not args.dry_run and (fetched or absent or missed):
        path = paper_abstract.save(radar_dir, cache)
        print(f"  wrote {path}  (+{fetched} 摘要, {absent} 源方无摘要, {missed} 未取到, "
              f"{time.time() - started:.0f}s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
