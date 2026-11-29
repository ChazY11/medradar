#!/usr/bin/env python3
"""Materialise the top rising terms per field into ``field_rising``.

`field_trend` keeps one row per field - the one the sort and the rank use. An engineer reading the cross-field
list wants a few words per field, and computing that live costs about a second per field (measured 2026-11-29 on
the production store), which is why it is stored instead.

    python3 tools/rising_terms.py --reference /srv/medradar/reference_slim.db
    python3 tools/rising_terms.py --summary

It reads the fields the register knows about and skips any field whose recent window is too small to rank, using
the same threshold the sort uses (`paper_passes.TREND_MIN_PAPERS`) rather than a second number.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from medradar.radar import paper_passes
from medradar.radar.reference import UdiReference  # noqa: E402 - after the path insert


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", default="/srv/medradar/reference_slim.db")
    parser.add_argument("--limit", type=int, default=5, help="terms kept per field (default 5)")
    parser.add_argument("--summary", action="store_true", help="print what is stored and exit")
    args = parser.parse_args()

    store = UdiReference(args.reference)
    try:
        if args.summary:
            stored = paper_passes.field_rising(store)
            print(f"  fields: {len(stored)}")
            for specialty, rows in list(stored.items())[:5]:
                top = rows[0]
                print(f"  {specialty}: {top['term']} {top['recent']}/{top['recent_total']} "
                      f"(baseline {top['baseline']}/{top['baseline_total']})")
            return 0

        try:
            fields = [str(row[0]) for row in store.conn.execute(
                "SELECT DISTINCT medical_specialty FROM product_code_class"
                " WHERE COALESCE(medical_specialty,'') <> '' ORDER BY medical_specialty")]
        except Exception as error:  # noqa: BLE001 - no register, nothing to do
            print(f"  读不到领域表: {error}")
            return 1

        written = 0
        skipped = 0
        for specialty in fields:
            try:
                result = paper_passes.emerging_terms_cached(store, specialty)
            except Exception as error:  # noqa: BLE001 - one field failing is not the run failing
                print(f"  {specialty}: {type(error).__name__}: {error}")
                skipped += 1
                continue
            terms = list(result.get("terms") or [])
            recent_total = int(result.get("recent") or 0)
            baseline_total = int(result.get("baseline") or 0)
            if not terms:
                skipped += 1
                continue
            rows = paper_passes.store_field_rising(
                store, specialty, terms, recent_total=recent_total,
                baseline_total=baseline_total, limit=args.limit)
            written += rows
            print(f'{{"field": "{specialty}", "terms": {rows}, "recent_total": {recent_total}, '
                  f'"baseline_total": {baseline_total}}}')
        print(f"  done: {written} rows · {skipped} fields skipped (no sample)")
        return 0
    finally:
        store.close()


if __name__ == "__main__":
    raise SystemExit(main())
