"""Is the recorded external measurement of our entry still current?

Why this is not "probe the ports"
---------------------------------
The self-check runs on the server. A server probing its own public IP reaches the loopback path and reports success whether
or not the firewall is open, so an on-box probe would be worse than none: it would turn "blocked" into "fine".

What can be checked on the box is the **record**: does `entry_probe.json` exist, when was it taken, from where, and does its
verdict still describe the state the page shows? A measurement older than the freshness window is not evidence, it is
history.

    python tools/entry_probe_check.py                 # exit 0 = current, 1 = stale/missing, 3 = cannot read
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

#: Days after which a recorded measurement stops being evidence. The firewall can change in an afternoon; a week is the
#: longest window in which "80/443 are closed" is still a statement about now.
FRESH_DAYS = 7.0


def _radar_dir(value: str | None = None) -> Path:
    return Path(value or os.environ.get("MEDRADAR_RADAR_DIR") or "/srv/medradar/data/radar")


def check(radar_dir: str | None = None) -> dict[str, object]:
    path = _radar_dir(radar_dir) / "entry_probe.json"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        return {"verdict": "missing", "path": str(path), "reason": "还没有站外实测记录"}
    except ValueError as error:
        return {"verdict": "unreadable", "path": str(path), "reason": f"记录读不出来（{type(error).__name__}）"}

    stamp = str(state.get("at") or "")
    try:
        when = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return {"verdict": "unreadable", "path": str(path), "reason": f"记录里的时间读不出来：{stamp!r}"}

    hours = (datetime.now(timezone.utc) - when).total_seconds() / 3600.0
    days = hours / 24.0
    fresh = days <= FRESH_DAYS
    return {
        "verdict": "fresh" if fresh else "stale",
        "path": str(path),
        "at": stamp,
        "days": round(days, 1),
        "vantage": str(state.get("vantage") or "未声明"),
        "entry": str(state.get("verdict") or ""),
        "open": list(state.get("stable_reachable") or []),
        "reason": "" if fresh else f"站外实测已经 {days:.1f} 天没更新（上限 {FRESH_DAYS:.0f} 天）",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radar-dir", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    report = check(args.radar_dir)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        kind = report["verdict"]
        if kind == "missing":
            print(f"  {report['reason']}——页面会说「不猜」，而不是「没问题」")
        elif kind == "unreadable":
            print(f"  {report['reason']}")
        else:
            open_ports = ", ".join(str(p) for p in report["open"]) or "无"
            print(f"  {report['at']}（{report['days']} 天前）· 观测点 {report['vantage']} · "
                  f"80/443 通的有：{open_ports}")
            if kind == "stale":
                print(f"  {report['reason']}")

    if report["verdict"] == "fresh":
        return 0
    if report["verdict"] in ("missing", "stale"):
        return 1
    return 3


if __name__ == "__main__":
    raise SystemExit(main())
