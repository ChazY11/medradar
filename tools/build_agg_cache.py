"""Materialise the three whole-database aggregates so a cold process reads numbers instead of computing them.

Programme round 5, closing the third regime of K-9. Measured: an uncached `/compare` pair costs 4-5 s in a **cold process**, and 4.3 s of that
is `term_field_spread` (2.9 s), `failure_index.coverage` (0.5 s) and `product_code_census` (0.5 s). The in-process memo only helps after the
first call, so the first reader after every restart paid it.

The three are pure functions of the database contents, so they can be computed once by the nightly job and read back as JSON:

    agg_cache(name TEXT PRIMARY KEY, payload TEXT NOT NULL, built_at TEXT NOT NULL)

Total payload measured on the live store: ~146 KB (10,365 terms, 6 coverage keys, 946 codes) - small enough to read in one statement.

The reader path (`dbmemo.aggregate(..., materialised=True)`) tries the table first and falls back to computing, so a deployment without the
cache still works, just slower. The writer is this tool, run by the nightly job; nothing writes during a read.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TABLE = "agg_cache"

SOURCES: tuple[tuple[str, str], ...] = (
    ("term_field_spread", "medradar.radar.papers_index:term_field_spread"),
    ("failure_coverage", "medradar.radar.failure_index:_coverage_uncached"),
    ("product_code_census", "medradar.radar.code_census:product_code_census"),
)


def ensure_table(reference) -> None:
    reference.conn.execute(
        f"CREATE TABLE IF NOT EXISTS {TABLE} ("
        "name TEXT PRIMARY KEY, payload TEXT NOT NULL, built_at TEXT NOT NULL)")
    reference.conn.commit()


def build(reference) -> dict[str, int]:
    """Compute every aggregate and store it. Returns name -> payload size in bytes."""
    ensure_table(reference)
    import importlib

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    sizes: dict[str, int] = {}
    for name, target in SOURCES:
        module_name, _, attr = target.partition(":")
        function = getattr(importlib.import_module(module_name), attr)
        # The exported name is the memo wrapper; compute with the raw function so a rebuild never stores the payload it was meant to replace.
        function = getattr(function, "__wrapped__", function)
        payload = function(reference)
        text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        reference.conn.execute(
            f"INSERT OR REPLACE INTO {TABLE} (name, payload, built_at) VALUES (?, ?, ?)",
            (name, text, stamp))
        sizes[name] = len(text)
    reference.conn.commit()
    return sizes


def read(reference, name: str):
    """The stored payload, or None when the table or the row is absent."""
    try:
        row = reference.conn.execute(
            f"SELECT payload FROM {TABLE} WHERE name = ?", (name,)).fetchone()
    except Exception:  # noqa: BLE001 - no table yet is an answer, not an error
        return None
    if not row:
        return None
    try:
        return json.loads(row[0])
    except ValueError:
        return None


def built_at(reference) -> str | None:
    try:
        row = reference.conn.execute(f"SELECT MAX(built_at) FROM {TABLE}").fetchone()
    except Exception:  # noqa: BLE001
        return None
    return str(row[0]) if row and row[0] else None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="/srv/medradar/reference_slim.db")
    args = parser.parse_args(argv)

    from medradar.radar.reference import UdiReference

    reference = UdiReference(args.db)
    try:
        sizes = build(reference)
    finally:
        reference.close()
    total = sum(sizes.values())
    print(f"  materialised {len(sizes)} aggregates, {total:,} bytes: "
          + ", ".join(f"{k} {v:,}B" for k, v in sizes.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
