#!/usr/bin/env python3
"""Measure page latency together with the state of the box that produced it.

Round 22 of the programme. Round 21 closed a ten-round-old "10x slowdown" by discovering the numbers had been taken **while the warm-up unit was
running**: the same `/compare` pair rendered in 75 ms on a quiet box and 2999 ms on a busy one. A latency figure without the load average and the
warm-up state is not a measurement, it is a rumour — and I produced several of those.

So this tool measures the two together and refuses to pretend:

    python3 tools/latency_sweep.py                    # local, all pages
    python3 tools/latency_sweep.py --base https://medradar.icu
    python3 tools/latency_sweep.py --require-quiet     # exit 1 when the box is busy

Verdicts:

    quiet   load1 <= --max-load and the warm-up unit is inactive   numbers describe the site
    busy    otherwise                                              numbers describe the contention
    unknown cannot read the box (not the host)

Exit codes: 0 quiet (or busy without --require-quiet), 1 busy with --require-quiet, 2 the service did not answer.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request

#: The pages worth watching: the slowest ones from the round-20 sweep plus the landing page as a floor.
PAGES: tuple[tuple[str, str], ...] = (
    ("首页", "/"),
    ("公司", "/company?q=Medtronic"),
    ("器械", "/device?query=K213506"),
    ("产品码", "/code?code=NKB"),
    ("技术领域", "/area?name=Orthopedic"),
    ("对比(已缓存)", "/compare?q=Medtronic,Bauerfeind"),
    ("对比(新组合)", "/compare?q=SeaSpine,Alphatec"),
    ("数据覆盖", "/sources"),
    ("运维", "/ops"),
)


def box_state(max_load: float = 1.5) -> dict[str, object]:
    """What else is running, in the two forms that changed my own conclusions."""
    try:
        with open("/proc/loadavg", encoding="utf-8") as handle:
            load1, load5, load15 = (float(part) for part in handle.read().split()[:3])
    except Exception:  # noqa: BLE001 - not a Linux box, so the state is unknown, not quiet
        return {"available": False, "quiet": None, "why": "读不到 /proc/loadavg"}

    warm = "unknown"
    if shutil.which("systemctl"):
        try:
            completed = subprocess.run(["systemctl", "is-active", "medradar-warm.service"],
                                       capture_output=True, text=True, timeout=10)
            warm = completed.stdout.strip() or "unknown"
        except Exception:  # noqa: BLE001
            warm = "unknown"

    quiet = load1 <= max_load and warm in ("inactive", "failed", "unknown")
    return {"available": True, "load1": load1, "load5": load5, "load15": load15,
            "warm": warm, "quiet": quiet, "max_load": max_load,
            "why": "" if quiet else f"load1={load1} > {max_load} 或 warm={warm}"}


def measure(base: str, path: str, timeout: float) -> dict[str, object]:
    started = time.perf_counter()
    try:
        request = urllib.request.Request(base + path, headers={"X-Medradar-Selfcheck": "1"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            status = response.status
            render = response.headers.get("x-response-time-ms")
            phases = response.headers.get("x-render-phases")
    except (urllib.error.URLError, OSError, TimeoutError) as error:
        return {"ok": False, "error": f"{type(error).__name__}: {error}"}
    return {"ok": True, "status": status, "total_ms": (time.perf_counter() - started) * 1000.0,
            "render_ms": float(render) if render else None, "phases": phases, "bytes": len(body)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--max-load", type=float, default=1.5,
                        help="load1 above this means the numbers describe contention, not the site")
    parser.add_argument("--require-quiet", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    state = box_state(args.max_load)
    rows = []
    for label, path in PAGES:
        rows.append({"label": label, "path": path, **measure(args.base, path, args.timeout)})

    verdict = "unknown" if state.get("quiet") is None else ("quiet" if state["quiet"] else "busy")
    if args.json:
        print(json.dumps({"box": state, "verdict": verdict, "pages": rows}, ensure_ascii=False, indent=2))
    else:
        if state.get("available"):
            print(f"  盒子: load1={state['load1']:.2f} · warm={state['warm']} · 判定 {verdict}"
                  + (f"（{state['why']}）" if state["why"] else ""))
        else:
            print(f"  盒子: {state.get('why')} · 判定 unknown")
        width = max(len(row["label"]) for row in rows)
        for row in rows:
            if not row.get("ok"):
                print(f"  {row['label']:<{width}}  ERR  {row.get('error')}")
                continue
            render = f"{row['render_ms']:.0f}ms" if row["render_ms"] is not None else "—"
            print(f"  {row['label']:<{width}}  {row['total_ms']:7.0f} ms  (服务端 {render:>7})  {row['status']}")
        slowest = max((row for row in rows if row.get("ok")), key=lambda r: r["total_ms"], default=None)
        if slowest:
            print(f"  最慢 {slowest['label']}: {slowest['total_ms']:.0f} ms  "
                  f"[{verdict}]")
        if verdict == "busy":
            print("  注意：这些数字描述的是当时的争用，不是站点的能力——重跑前先等盒子安静。")

    if any(not row.get("ok") for row in rows):
        return 2
    if args.require_quiet and verdict != "quiet":
        print(f"  FAIL: 盒子不安静（{verdict}），这个延迟数字不能当结论")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
