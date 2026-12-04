#!/usr/bin/env python3
"""Measure CPU spent per request, instead of quoting a CPU percentage.

Round 29 of the programme, correcting my own analysis. For five rounds I described the box as "saturated by two scrapers at 56-60% CPU". Round 29
counted the requests: **832 in an hour, 568 distinct, of which the two scrapers sent 173** - three a minute. Then it sampled the process over a
quiet 30 s interval:

    CPU 20% · 10 requests in that window · 0.33 req/s

That is not saturation. It is **~0.6 s of CPU per request**, and every "56%" reading I had quoted was taken seconds after my own probe loop of
20-40 curls. The number was real; the attribution was wrong.

This tool exists so the next such claim is made the same way: sample the process's own CPU ticks over an interval, count the requests it served in
that interval, and report cost per request.

    python3 tools/cpu_per_request.py                  # 30 s window
    python3 tools/cpu_per_request.py --seconds 120 --unit medradar-radar-web

A percentage alone cannot tell "busy machine" from "expensive work". This can.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time


def _ticks(pid: int) -> int:
    with open(f"/proc/{pid}/stat", encoding="utf-8") as handle:
        fields = handle.read().split()
    # utime + stime are fields 14 and 15 (1-based) in /proc/<pid>/stat.
    return int(fields[13]) + int(fields[14])


def _requests(unit: str, window_seconds: int) -> int:
    """How many requests the unit served in the window, from its own journal."""
    # Relative, not an absolute timestamp: `journalctl --since` reads the string in the host's local time while `datetime.now(timezone.utc)`
    # formats UTC, and on this box that is an eight-hour gap - the first version of this tool reported "0 requests" for a window that had
    # traffic, and I nearly concluded the process was burning half a core while idle.
    since = f"-{int(window_seconds) + 2}s"
    try:
        completed = subprocess.run(
            ["journalctl", "-u", unit, "--no-pager", "-q", "--since", since],
            capture_output=True, text=True, timeout=20)
    except Exception:  # noqa: BLE001 - no journal means the request count is unknown, not zero
        return -1
    # A user that cannot read the journal gets exit 1 and *no output*. Counting lines then reports zero requests, and zero requests next to a
    # busy process reads as "burning CPU while idle" - which is exactly the wrong conclusion I drew before checking this return code.
    if completed.returncode != 0:
        return -1
    return sum(1 for line in completed.stdout.splitlines() if "INFO:" in line)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unit", default="medradar-radar-web")
    parser.add_argument("--seconds", type=int, default=30)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        pid = int(subprocess.run(["systemctl", "show", args.unit, "-p", "MainPID", "--value"],
                                 capture_output=True, text=True, timeout=10).stdout.strip())
    except Exception:  # noqa: BLE001
        print(f"  说不了：取不到 {args.unit} 的 PID")
        return 3
    if pid <= 0:
        print(f"  说不了：{args.unit} 没有主进程")
        return 3

    hz = 100
    try:
        hz = int(subprocess.run(["getconf", "CLK_TCK"], capture_output=True, text=True, timeout=5).stdout.strip())
    except Exception:  # noqa: BLE001 - 100 is the value on this platform
        pass

    started = _ticks(pid)
    load_before = open("/proc/loadavg", encoding="utf-8").read().split()[:1]
    time.sleep(args.seconds)
    finished = _ticks(pid)
    load_after = open("/proc/loadavg", encoding="utf-8").read().split()[:1]

    cpu_seconds = (finished - started) / hz
    served = _requests(args.unit, args.seconds)
    cores = len([line for line in open("/proc/cpuinfo", encoding="utf-8") if line.startswith("processor")]) or 1

    result = {
        "unit": args.unit,
        "window_seconds": args.seconds,
        "cpu_seconds": round(cpu_seconds, 2),
        "cpu_percent_of_one_core": round(cpu_seconds / args.seconds * 100.0, 1),
        "cpu_percent_of_box": round(cpu_seconds / (args.seconds * cores) * 100.0, 1),
        "requests": served,
        "ms_per_request": round(cpu_seconds * 1000.0 / served, 1) if served > 0 else None,
        "load_before": load_before,
        "load_after": load_after,
        "cores": cores,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"  {args.unit} · {args.seconds}s 窗口 · {cores} 核")
        print(f"    CPU {result['cpu_seconds']}s = 单核 {result['cpu_percent_of_one_core']}% / 整机 {result['cpu_percent_of_box']}%")
        if served < 0:
            print("    请求数读不到（这个用户没有 journal 权限；用 root 或加入 systemd-journal 组再跑）")
        else:
            print(f"    该窗口内服务请求 {served} 次"
                  + (f" · 每次 {result['ms_per_request']} ms CPU" if result["ms_per_request"] else " · 没有请求，无法折算"))
        print(f"    load {load_before[0]} → {load_after[0]}")
        if served == 0:
            print("    注意：确实没有流量时的 CPU 是空转成本（预热、定时器、看门狗），不是按请求计的。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
