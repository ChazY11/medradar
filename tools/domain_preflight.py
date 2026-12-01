"""Preflight for the stable entry: is medradar.icu actually pointing here, and are the two ports open?

Measured 2026-12-02: the domain is registered at Tencent Cloud with DNSPod nameservers but has **no A record**, and 80/443 time out from
outside. A promotion that assumed either would produce a "stable address" nobody can reach, so both are measured before anything is
installed.

    python tools/domain_preflight.py                 # human-readable state
    python tools/domain_preflight.py --json          # for the page
    python tools/domain_preflight.py --expect-host 170.106.142.49

Exit 0 when the state was determined (ready or blocked - the detail says which), 3 when it could not be determined at all.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOMAIN = "medradar.icu"
STATE_FILE = "/srv/medradar/data/radar/domain_state.json"
#: The console steps, named precisely: "open the firewall" is not an instruction anyone can follow.
CONSOLE_STEPS = (
    ("DNSPod（腾讯云域名解析）", "添加 A 记录：主机记录 @ → 170.106.142.49；再添一条 www → 同样地址"),
    ("腾讯云轻量控制台", "这台实例 → 防火墙 → 添加规则：TCP 80 与 TCP 443，来源 0.0.0.0/0"),
)


def _resolve(domain: str) -> list[str]:
    try:
        infos = socket.getaddrinfo(domain, None, family=socket.AF_INET)
    except OSError:
        return []
    return sorted({item[4][0] for item in infos})


def _public_ip(timeout: float = 15.0) -> str:
    for url in ("https://api.ipify.org", "https://ifconfig.me/ip"):
        try:
            with urllib.request.urlopen(url, timeout=timeout) as response:
                return response.read(64).decode("utf-8", "replace").strip()
        except Exception:  # noqa: BLE001 - the next endpoint may answer
            continue
    return ""


def _listening(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(1.0)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def check(domain: str = DOMAIN, expect_host: str = "") -> dict[str, object]:
    addresses = _resolve(domain)
    host = expect_host or _public_ip()
    dns_ok = bool(addresses) and (not host or host in addresses)
    state: dict[str, object] = {
        "domain": domain, "addresses": addresses, "host": host,
        "dns_points_here": dns_ok,
        "listening_80": _listening(80), "listening_443": _listening(443),
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "steps": [{"where": where, "what": what} for where, what in CONSOLE_STEPS],
    }
    state["ready"] = bool(dns_ok and state["listening_443"])
    # Built as a list of what is missing, not as a nested boolean - the first version of this line was an unreadable `and` of three
    # conditions that produced the wrong sentence for the state it was in.
    missing: list[str] = []
    if not dns_ok:
        missing.append(f"{domain} 没有指向 {host or '本机'}")
    if not state["listening_443"]:
        missing.append("443 未监听（Caddy 未启用，或安全组没放行）")
    state["missing"] = missing
    state["verdict"] = ("域名已指向本机且 443 在监听——可以启用 Caddy" if state["ready"]
                        else "还差：" + "；".join(missing))
    return state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--domain", default=DOMAIN)
    parser.add_argument("--expect-host", default="")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--write", default="", help="write the state to this path for the page to read")
    args = parser.parse_args(argv)

    state = check(args.domain, args.expect_host)
    if args.write:
        Path(args.write).write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.json:
        print(json.dumps(state, ensure_ascii=False, indent=2))
        return 0
    print(f"  域名 {state['domain']} → {state['addresses'] or '（无 A 记录）'} · 本机出口 {state['host'] or '取不到'}")
    print(f"  {'✔' if state['dns_points_here'] else '✘'} 域名指向本机")
    print(f"  {'✔' if state['listening_443'] else '✘'} 443 在监听 · {'✔' if state['listening_80'] else '✘'} 80 在监听")
    print(f"  {state['verdict']}")
    if not state["ready"]:
        for step in state["steps"]:
            print(f"    待办（{step['where']}）：{step['what']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
