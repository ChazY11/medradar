"""Probe the public entry from **outside** and record the answer where the site can read it.

Why a separate tool
-------------------
A host cannot test its own inbound reachability: a successful connect to its own public IP goes through the loopback path
and proves nothing. So this runs from wherever the operator is (a workstation, another box) and writes the result next to
the page that needs it:

    python tools/entry_audit.py --write                 # probe 80/443/8791 and record
    python tools/entry_audit.py --json                  # probe and print, record nothing

The record is a statement with a **vantage and a time**: 「从办公网 2026-12-01T01:20Z 测，80 与 443 都不通」. Without those
two fields the page would be repeating a rumour.

    exit 0 = at least one of 80/443 reachable (a stable entry is possible)
    exit 1 = both closed (nothing to switch to yet)
    exit 3 = could not test (no network, bad host)
"""

from __future__ import annotations

import argparse
import json
import os
import socket
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

#: Ports that would let the site leave the free relay: 443 needs a certificate, 80 is enough for a redirect + ACME.
STABLE_PORTS = (443, 80)
#: Kept for context: the app's own port is never exposed and a probe against it should fail.
CONTEXT_PORTS = (8791,)


def probe(host: str, port: int, timeout: float) -> dict[str, object]:
    started = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return {"port": port, "open": True, "seconds": round(time.perf_counter() - started, 3)}
    except OSError as error:
        return {"port": port, "open": False, "seconds": round(time.perf_counter() - started, 3),
                "reason": type(error).__name__}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="170.106.142.49")
    parser.add_argument("--timeout", type=float, default=6.0)
    parser.add_argument("--vantage", default="", help="where this ran, e.g. 办公网 / 另一台 VPS")
    parser.add_argument("--write", action="store_true", help="record the result for the page to read")
    # 第 269 轮实测：这个工具默认写 `out/entry_probe.json`，而页面与 entry_probe_check 读的是
    # `<MEDRADAR_RADAR_DIR or /srv/medradar/data/radar>/entry_probe.json`。
    # **写的地方没人读**，于是站外实测永远停在 9.9 天前，selfcheck 报「已过期」。
    # 默认值改成与读者同一个目录；--out 仍可显式覆盖（想把记录先落本地再拷过去时用）。
    parser.add_argument("--radar-dir", default=os.environ.get("MEDRADAR_RADAR_DIR")
                        or "/srv/medradar/data/radar")
    parser.add_argument("--out", default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    try:
        socket.gethostbyname(args.host)
    except OSError as error:
        print(f"  说不了：解析不了 {args.host}（{type(error).__name__}）")
        return 3

    ports = [probe(args.host, port, args.timeout) for port in STABLE_PORTS + CONTEXT_PORTS]
    stable = [item for item in ports if item["port"] in STABLE_PORTS and item["open"]]
    report = {
        "host": args.host,
        "ports": ports,
        "stable_reachable": [item["port"] for item in stable],
        "vantage": args.vantage or "未声明",
        "at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "verdict": "possible" if stable else "blocked",
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for item in ports:
            mark = "通" if item["open"] else "不通"
            extra = "" if item["open"] else f"（{item.get('reason')}）"
            print(f"  {args.host}:{item['port']:<5} {mark:>3}  {item['seconds']}s {extra}")
        if stable:
            print(f"  稳定入口可行：{', '.join(str(p) for p in report['stable_reachable'])} 是通的")
        else:
            print("  稳定入口还不可行：80 与 443 都不通——挡在实例防火墙，不在系统里")

    if args.write:
        path = Path(args.out) if args.out else Path(args.radar_dir) / "entry_probe.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"  已记录：{path}")

    return 0 if stable else 1


if __name__ == "__main__":
    raise SystemExit(main())
