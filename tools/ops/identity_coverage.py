"""R25: identity coverage on events, measured as a number that can be re-measured.

The first two attempts at this number were wrong about the question (15.8%, then 63.0%), because they searched
for the identifiers I expected rather than the ones the sources write. The third pass found 1,827 / 1,956 =
93.4%. A coverage figure that only exists in a chat message will be re-guessed next month, so it lives here.

What it reports, per source: events in the window, how many carry a resolvable identifier, and - separately -
the ones that carry none because none exists (`media`: press releases, MHRA notices). Mixing those two into one
"gap" percentage is how a report tells you 6.6% of your data is broken when it is not.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"

#: One definition, imported rather than copied: a drift between the tool and the API would make the coverage
#: number describe a different question than the payload answers.
from medradar.radar.identity import IDENTITY_KEYS, is_media_source  # noqa: E402


def _ro(db: str) -> sqlite3.Connection:
    connection = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=30)
    connection.row_factory = sqlite3.Row
    return connection


def coverage(db: str, *, days: int = 0) -> dict:
    """days=0 means all history; otherwise `first_detected_at` inside the window."""
    connection = _ro(db)
    try:
        sql = "SELECT source_id, extra_json FROM intel_event"
        params: tuple = ()
        if days:
            sql += " WHERE first_detected_at >= ?"
            params = ((datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds"),)
        rows = connection.execute(sql, params).fetchall()
    finally:
        connection.close()

    total: Counter = Counter()
    with_id: Counter = Counter()
    media: Counter = Counter()
    kinds: Counter = Counter()
    examples: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        source = row["source_id"]
        total[source] += 1
        try:
            extra = json.loads(row["extra_json"] or "{}")
        except (TypeError, ValueError):
            extra = {}
        # `IDENTITY_KEYS` is a sequence of (key, kind) pairs - the kind is what the API reports. Iterating it as if
        # it were a list of strings counted 0 of 1,956 events for one deploy (measured on the box): the tuple was
        # passed to `extra.get()`, which returned None for every row.
        hit = next((key for key, _kind in IDENTITY_KEYS if extra.get(key)), None)
        if hit:
            with_id[source] += 1
            kinds[hit] += 1
        elif is_media_source(source):
            media[source] += 1
        elif len(examples[source]) < 3:
            examples[source].append(str(extra)[:80])

    events = sum(total.values())
    identified = sum(with_id.values())
    media_total = sum(media.values())
    return {
        "window_days": days or None,
        "events": events,
        "identified": identified,
        "identified_share": round(identified / events, 4) if events else 0.0,
        "no_identifier_exists": media_total,
        "unexplained": events - identified - media_total,
        "kinds": dict(kinds.most_common()),
        "by_source": [
            {"source": source, "events": count, "identified": with_id[source],
             "media": media[source],
             "share": round(with_id[source] / count, 3) if count else 0.0}
            for source, count in total.most_common()
        ],
        "unexplained_examples": {k: v for k, v in examples.items() if v},
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--days", type=int, default=0, help="0 = all history")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = coverage(args.db, days=args.days)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    print(f"事件身份覆盖率 · {report['events']:,} 条事件 · 窗口 {report['window_days'] or '全部历史'}")
    print(f"  有可解析编号 {report['identified']:,} ({report['identified_share']:.1%}) · "
          f"本就无编号（媒体/通告）{report['no_identifier_exists']:,} · "
          f"说不清 {report['unexplained']:,}")
    print(f"  编号种类: {report['kinds']}")
    print(f"\n  {'source':<26}{'events':>8}{'with id':>9}{'media':>7}{'share':>8}")
    for row in report["by_source"]:
        print(f"  {row['source'][:25]:<26}{row['events']:>8,}{row['identified']:>9,}"
              f"{row['media']:>7,}{row['share']:>8.1%}")
    if report["unexplained_examples"]:
        print("\n  说不清的样本（该有编号却没有，值得单独看）:")
        for source, items in report["unexplained_examples"].items():
            print(f"   {source}: {items[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
