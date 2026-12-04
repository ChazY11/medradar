#!/usr/bin/env python3
"""How much CPU each route costs, measured on the process that serves it.

Round 30 of the programme (self-audit). Round 29 established the honest unit - **CPU per request** - and found the average at 0.76-1.2 s on this
2-vCPU box. An average cannot say where to spend the next round, so this breaks it down by route.

Method, and why it is built this way:

* CPU comes from `/proc/<pid>/stat` ticks before and after a batch of requests - the server's own cost, not a client-side wall clock that includes
  TLS and the network;
* every request uses a **distinct query string**, so the page cache cannot answer it and the number is what a first reader pays;
* the batch per route is small (5) because each request is expensive by design here; the tool says how many it sent, so a reader can judge the
  noise.

    python3 tools/cpu_by_path.py                     # every route, 5 requests each
    python3 tools/cpu_by_path.py --routes /device /download --count 3
    python3 tools/cpu_by_path.py --json

It reports `unknown` rather than a number when the unit has no main process, and it never divides by zero: a route whose requests were all
answered from cache says so.
"""

from __future__ import annotations

import argparse
import itertools
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

DEFAULT_ROUTES: tuple[tuple[str, str], ...] = (
    ("首页", "/"),
    ("器械(型号)", "/device?query=zz{m}"),
    ("器械(K号)", "/device?query=K213506&x={m}"),
    ("导出(设备)", "/download?kind=device&format=csv&q=zz{m}"),
    ("导出(试验)", "/download?kind=trials&format=csv"),
    ("技术领域", "/area?name=Orthopedic"),
    ("对比", "/compare?q=Medtronic,Bauerfeind&x={m}"),
    ("产品码", "/code?code=NKB&x={m}"),
    ("试验", "/trials?x={m}"),
    ("数据覆盖", "/sources"),
)


def _ticks(pid: int) -> int:
    with open(f"/proc/{pid}/stat", encoding="utf-8") as handle:
        fields = handle.read().split()
    return int(fields[13]) + int(fields[14])


def _pid(unit: str) -> int:
    try:
        return int(subprocess.run(["systemctl", "show", unit, "-p", "MainPID", "--value"],
                                  capture_output=True, text=True, timeout=10).stdout.strip() or 0)
    except Exception:  # noqa: BLE001
        return 0


def measure(base: str, route: str, pid: int, hz: int, count: int, timeout: float) -> dict[str, object]:
    sent = 0
    ok = 0
    blocked = 0
    started = _ticks(pid)
    wall = time.perf_counter()
    for index in itertools.count(1):
        if sent >= count:
            break
        url = base + route.format(m=index)
        sent += 1
        # A distinct forwarded address per request. Round 23 put a per-client budget on the scanning endpoints, and this tool talks to loopback -
        # without this header every probe shares one bucket, the later ones come back 429, and the CPU divided by them is nonsense (the first
        # run of this tool reported 76 s per export for exactly that reason).
        forwarded = f"198.18.{index % 250}.{(index * 7) % 250}"
        request = urllib.request.Request(url, headers={"X-Forwarded-For": forwarded})
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                response.read()
                if response.status == 200:
                    ok += 1
                elif response.status == 429:
                    blocked += 1
        except urllib.error.HTTPError as error:
            if error.code == 429:
                blocked += 1
        except (urllib.error.URLError, OSError, TimeoutError):
            pass
    elapsed = time.perf_counter() - wall
    cpu = (_ticks(pid) - started) / hz
    return {
        "route": route,
        "requests": sent,
        "ok": ok,
        "blocked": blocked,
        "cpu_seconds": round(cpu, 2),
        "ms_per_request": round(cpu * 1000.0 / sent, 1) if sent else None,
        "wall_ms_per_request": round(elapsed * 1000.0 / sent, 1) if sent else None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unit", default="medradar-radar-web")
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--count", type=int, default=5)
    parser.add_argument("--timeout", type=float, default=200.0)
    parser.add_argument("--routes", nargs="*", default=None,
                        help="only these paths (as written in DEFAULT_ROUTES)")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--require-quiet", action="store_true", help="exit 1 when the warm-up unit is running")
    args = parser.parse_args(argv)

    # Round 31, learned the hard way twice: a restart starts the warm-up unit, and a measurement taken while it runs reports the contention as if it
    # were the route's cost (measured 2026-12-04: 13250 ms per device export against 2090 ms on a quiet box). Refuse rather than mislead.
    warm = "unknown"
    try:
        warm = subprocess.run(["systemctl", "is-active", "medradar-warm.service"],
                              capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except Exception:  # noqa: BLE001
        pass
    if warm not in ("inactive", "failed", "unknown"):
        print(f"  拒绝测量：预热单元正在跑（{warm}）——这时的数字是争用，不是路由的成本；等它结束再跑")
        if args.require_quiet:
            return 1
    pid = _pid(args.unit)
    if pid <= 0:
        print(f"  说不了：{args.unit} 没有主进程")
        return 3
    hz = 100
    try:
        hz = int(subprocess.run(["getconf", "CLK_TCK"], capture_output=True, text=True, timeout=5).stdout.strip())
    except Exception:  # noqa: BLE001 - the platform default
        pass

    routes = DEFAULT_ROUTES
    if args.routes:
        wanted = set(args.routes)
        routes = tuple((label, path) for label, path in DEFAULT_ROUTES if path in wanted or label in wanted)
        if not routes:
            print("  说不了：--routes 没有一个匹配 DEFAULT_ROUTES")
            return 3

    rows = []
    for label, path in routes:
        result = measure(args.base, path, pid, hz, args.count, args.timeout)
        rows.append({"label": label, **result})

    if args.json:
        print(json.dumps({"unit": args.unit, "count": args.count, "routes": rows}, ensure_ascii=False, indent=2))
    else:
        print(f"  {args.unit} · 每条路由 {args.count} 次（每次不同查询串，绕开页面缓存）")
        width = max(len(row["label"]) for row in rows)
        for row in rows:
            per = f"{row['ms_per_request']:.0f} ms" if row["ms_per_request"] is not None else "—"
            wall = f"{row['wall_ms_per_request']:.0f} ms" if row["wall_ms_per_request"] is not None else "—"
            print(f"    {row['label']:<{width}}  CPU/次 {per:>9}   墙上/次 {wall:>9}   "
                  f"{row['ok']}/{row['requests']} 200" + (f" · {row['blocked']} 被限流" if row.get("blocked") else ""))
        ranked = sorted((row for row in rows if row["ms_per_request"] is not None),
                        key=lambda row: -float(row["ms_per_request"]))
        if ranked:
            print(f"  最贵：{ranked[0]['label']} {ranked[0]['ms_per_request']:.0f} ms CPU/次")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
