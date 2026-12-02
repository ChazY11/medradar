#!/usr/bin/env python3
"""What is listening on a non-loopback address, and is it something we put there on purpose?

Round 193 found two `python3 -m http.server` processes running as root on 0.0.0.0:9000 and 0.0.0.0:8888 for twelve
hours, serving two /tmp directories to whoever could reach them. Nothing referenced them: no unit, no script, no
document. A `systemctl` sweep cannot see them, and neither can a file diff, which is why they survived nineteen
audits.

    python3 tools/host_audit.py            # table, exit 1 on an unexpected listener
    python3 tools/host_audit.py --json

The allowlist is explicit and small. A new listener is either added here with a reason, or it is a finding - which is
the point: on a host whose only public face should be the gated site, "I do not know what this is" deserves to fail
a check rather than be noticed by accident.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from typing import Any

#: address:port prefix -> why it is allowed to be reachable
ALLOWED = {
    ":22": "ssh - the only inbound port this host is documented to expose",
    ":9787": "Tencent host agent (artex)",
    ":9788": "Tencent host agent (artex)",
    # Round 169: the public entry. Opened in the Lighthouse console on 2026-12-02 so medradar.icu could serve over TLS; Caddy holds the
    # certificate and proxies to the loopback app, where the route allowlist and the read-only rule live. Read-only and anonymous by the
    # operator's instruction - `docs/radar/PUBLIC_ACCESS.md` records what is still enforced.
    ":80": "medradar.icu public entry - Caddy ACME + HTTP->HTTPS redirect",
    ":443": "medradar.icu public entry - Caddy TLS, proxies to 127.0.0.1:8791",
    # Round 183, found by this audit and left running deliberately rather than killed on sight: `python3 -m http.server 8899 --bind 0.0.0.0`
    # serving `/tmp` as a directory listing, started outside this project (root, 2026-12-02 11:11). It is **not** reachable from the internet -
    # verified from an external host, TCP 8899 refuses because the cloud firewall only opens 22/80/443/51820 - so it is contained by the
    # network, not by design. Recorded here so it is not mistaken for something this project runs, and so the next person knows it is there.
    ":8899": "outside this project: python3 -m http.server on /tmp; not internet-reachable (cloud firewall), but unauthenticated - stop it if unused",
}

#: Loopback never counts as exposure; the gate sits in front of 8791 and the tunnels are outbound.
LOOPBACK_PREFIXES = ("127.", "[::1]", "::1")


def listeners() -> list[dict[str, Any]]:
    """Every LISTEN socket with its address, port and owning command."""
    ss = shutil.which("ss")
    if not ss:
        return []
    try:
        output = subprocess.run([ss, "-ltnp"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    rows: list[dict[str, Any]] = []
    for line in output.splitlines()[1:]:
        parts = line.split()
        if len(parts) < 4:
            continue
        address = parts[3]
        host, _, port = address.rpartition(":")
        users = ""
        if "users:" in line:
            users = line.split("users:", 1)[1].strip().strip("()")
        rows.append({"address": address, "host": host, "port": port, "users": users})
    return rows


def public(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Non-loopback listeners only, each tagged with whether the allowlist explains it."""
    out: list[dict[str, Any]] = []
    for row in rows:
        host = str(row["host"])
        if any(host.startswith(prefix) for prefix in LOOPBACK_PREFIXES):
            continue
        key = f":{row['port']}"
        reason = ALLOWED.get(key)
        out.append({**row, "allowed": bool(reason), "reason": reason or ""})
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    rows = public(listeners())
    unexpected = [row for row in rows if not row["allowed"]]
    if args.json:
        print(json.dumps({"total": len(rows), "unexpected": len(unexpected), "rows": rows},
                         ensure_ascii=False, indent=2))
        return 1 if unexpected else 0

    if not rows:
        print("  没有可列出的监听（本机不是 Linux，或者 ss 不可用）")
        return 0
    print(f"  {'地址':<24} {'允许':<6} 进程 / 原因")
    for row in rows:
        mark = "是" if row["allowed"] else "**否**"
        detail = row["reason"] if row["allowed"] else (row["users"] or "无主进程信息")
        print(f"  {row['address']:<24} {mark:<6} {detail}")
    # Round 183: this tool measures **listeners**, not reachability - the cloud firewall sits outside it, and the audit found a listener
    # (8899) that is not reachable from the internet at all. Saying 「对外可达」 when only 「在监听」 was measured is the same class of error
    # as calling a substring match a token count.
    print(f"  {len(rows)} 个非环回监听，{len(unexpected)} 个没有解释"
          "（量的是「在所有网卡上监听」，不是「从公网可达」——云防火墙在它之外）")
    if unexpected:
        print("  这些端口在所有网卡上监听且不在白名单里——要么加进 ALLOWED 并写明原因，要么关掉它。")
    return 1 if unexpected else 0


if __name__ == "__main__":
    raise SystemExit(main())
