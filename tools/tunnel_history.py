#!/usr/bin/env python3
"""How long the public address actually survives, measured from its own history.

Measured 2026-11-30 over ten hours of `public_url_history.tsv`:

    40 distinct addresses; dominant interval **exactly 20 minutes**; shortest 3.9, median 18.8, longest 20.0

That is a property of the free localhost.run relay (its sessions expire), not of our script - the script reconnects
immediately and writes the new address each time. The consequence is what matters and had never been written down: **a
link to this deployment stops working within twenty minutes**, so "share the address" is not a use case the current entry
can serve, no matter how fast each address is.

    python3 tools/tunnel_history.py                        # the current address and how old it is
    python3 tools/tunnel_history.py --window-hours 24 --json

Exit code is 0 always except when the history file is unreadable: an unstable address is a fact to report, not an error in
the reporter.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

RADAR_DIR = "/srv/medradar/data/radar"
#: The observed 20-minute expiry. The claim this tool makes is "the relay is expiring us", which requires the median to be
#: *near* 20 - not "at least". The first version used `>= 15`, so a history whose median was 180 minutes (a tunnel that
#: stays up) was also reported as a free-tier expiry: a rule that fires on everything explains nothing.
FREE_TIER_TTL_MINUTES = 20
TTL_TOLERANCE_MINUTES = 5


def read_history(path: Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return rows
    for line in text.splitlines():
        stamp, _, url = line.partition("\t")
        if not stamp or not url:
            continue
        try:
            when = datetime.fromisoformat(stamp)
        except ValueError:
            continue
        rows.append({"at": when.isoformat(), "url": url.strip()})
    return rows


def summarise(rows: list[dict[str, str]], *, now: datetime | None = None,
              window_hours: float = 24.0) -> dict[str, object]:
    if not rows:
        return {"available": False}
    moment = now or datetime.now(timezone.utc).astimezone()
    stamps = [(datetime.fromisoformat(row["at"]), row["url"]) for row in rows]
    stamps.sort(key=lambda item: item[0])
    cutoff = moment - timedelta(hours=window_hours)
    recent = [item for item in stamps if item[0] >= cutoff]
    gaps = [(b[0] - a[0]).total_seconds() / 60 for a, b in zip(stamps, stamps[1:])]
    since = (moment - stamps[-1][0]).total_seconds() / 60
    median = sorted(gaps)[len(gaps) // 2] if gaps else None
    return {
        "available": True,
        "current_url": stamps[-1][1],
        "current_age_minutes": round(since, 1),
        "rotations_in_window": max(len(recent) - 1, 0),
        "distinct_in_window": len({url for _, url in recent}),
        "window_hours": window_hours,
        "first_seen": stamps[0][0].isoformat(),
        "median_interval_minutes": None if median is None else round(median, 1),
        "shortest_interval_minutes": None if not gaps else round(min(gaps), 1),
        "longest_interval_minutes": None if not gaps else round(max(gaps), 1),
        # The honest headline: how long a link someone else holds remains valid.
        "expected_lifetime_minutes": None if median is None else round(median, 0),
        "free_tier_expiry": bool(median is not None
                                 and abs(median - FREE_TIER_TTL_MINUTES) <= TTL_TOLERANCE_MINUTES),
        "total_addresses": len(stamps),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default=RADAR_DIR)
    parser.add_argument("--window-hours", type=float, default=24.0)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    path = Path(args.radar_dir) / "public_url_history.tsv"
    rows = read_history(path)
    data = summarise(rows, window_hours=args.window_hours)
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0 if data.get("available") else 2
    if not data.get("available"):
        print(f"  没有地址历史：{path} 不存在或是空的", file=sys.stderr)
        return 2
    print(f"  当前地址 {data['current_url']}（已存活 {data['current_age_minutes']} 分钟）")
    print(f"  过去 {data['window_hours']:.0f} 小时换了 {data['rotations_in_window']} 次，"
          f"{data['distinct_in_window']} 个不同地址；历史共 {data['total_addresses']} 个")
    print(f"  间隔：中位 {data['median_interval_minutes']} 分钟 · 最短 {data['shortest_interval_minutes']} · "
          f"最长 {data['longest_interval_minutes']}")
    if data["free_tier_expiry"]:
        print("  中位间隔约等于免费档的会话上限 → 是对方在到期踢我们，不是我们重连得差。"
              "别人手上的链接最多活这么久。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
