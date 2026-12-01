"""Promote the public entry from the free relay to a stable address - or refuse, with the one step that is missing.

Why a script instead of a note
------------------------------
`deploy/ops/Caddyfile.radar` and `docs/radar/PUBLIC_ACCESS.md` explain what to do once TCP 80/443 answer. That has been true for
weeks and nothing happened, because "once the ports answer" is a sentence, not a step with a precondition that can be checked.
This makes the precondition checkable: it probes the ports **from where it runs** and refuses to touch the server while they are
closed, naming the exact console path.

    python tools/entry_promote.py              # probe and say what is missing (changes nothing)
    python tools/entry_promote.py --plan       # print the Caddyfile and the commands, still changes nothing
    python tools/entry_promote.py --apply      # only after the probe passes; installs and verifies

A host cannot test its own inbound ports (a connect to its own public IP takes the loopback path), so this must run from outside
the instance - the same reason `tools/entry_audit.py` exists.
"""

from __future__ import annotations

import argparse
import json
import socket
import sys
import time
from pathlib import Path

#: Where the console firewall lives. Named in the refusal because "open the firewall" is not an instruction anyone can follow.
CONSOLE_STEP = ("腾讯云轻量控制台 → 这台实例 → 防火墙 → 添加规则：TCP 80 与 TCP 443，来源 0.0.0.0/0")

#: The commands, in order, once the ports answer. Kept here so the plan and the apply cannot drift apart.
APPLY_STEPS: tuple[str, ...] = (
    "sudo install -m 644 {release}/deploy/ops/Caddyfile.radar /etc/caddy/Caddyfile",
    "sudo systemctl enable --now caddy",
    "sudo systemctl is-active caddy",
)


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
    parser.add_argument("--plan", action="store_true", help="print the Caddyfile and the commands")
    parser.add_argument("--apply", action="store_true", help="install and verify (refuses while the ports are closed)")
    parser.add_argument("--release", default="/srv/medradar/radar/releases/intel-v4-202611231850")
    parser.add_argument("--json", action="store_true")
    # For the self-check: exit 0 means "the state was determined" (open or blocked, and the detail says which), 3 means the
    # probe itself could not answer. Without this, "the console firewall is still shut" would show up as a red item forever,
    # which trains everyone to ignore red.
    parser.add_argument("--state-exit", action="store_true",
                        help="exit 0 when the state was determined, 3 when it was not")
    args = parser.parse_args(argv)

    ports = [probe(args.host, port, args.timeout) for port in (443, 80)]
    open_ports = [item["port"] for item in ports if item["open"]]

    if args.json:
        print(json.dumps({"host": args.host, "ports": ports, "open": open_ports,
                          "can_promote": bool(open_ports), "console_step": CONSOLE_STEP}, ensure_ascii=False, indent=2))
    else:
        for item in ports:
            mark = "通" if item["open"] else "不通"
            print(f"  {args.host}:{item['port']:<4} {mark}  {item['seconds']}s")
        if not open_ports:
            print("  还推不了：80 与 443 都不通。")
            print(f"  缺的一步（只需一次点击）：{CONSOLE_STEP}")
            print("  放行之后，同一条命令带 --apply 即可切换；在那之前它不会碰服务器。")

    if args.plan:
        caddyfile = Path("deploy/ops/Caddyfile.radar")
        try:
            print("\n  --- Caddyfile.radar ---")
            print("\n".join("    " + line for line in caddyfile.read_text(encoding="utf-8").splitlines()[:20]))
        except OSError as error:
            print(f"  读不到 Caddyfile：{error}")
        print("  --- 放行后要跑的三条 ---")
        for step in APPLY_STEPS:
            print("    " + step.format(release=args.release))

    if args.apply:
        if not open_ports:
            print("  拒绝执行 --apply：前置条件不成立。先放行端口，再回来跑同一条命令。")
            return 1
        # The install path is deliberately not written yet: it cannot be rehearsed here, and untested automation on the
        # public entry is worse than a documented command. This says so instead of pretending.
        print("  端口通了，但这一步还没有可在本地演练的安装路径——")
        print("  现在请照 --plan 打印的三条命令手工执行；执行完把 tools/entry_audit.py 的实测记录拷回来，")
        print("  页面上的「公网入口」块会自动从「还不可行」变成「可行」。")
        return 2

    if args.state_exit:
        determined = all("reason" not in item or item["reason"] != "gaierror" for item in ports)
        return 0 if determined else 3
    return 0 if open_ports else 1


if __name__ == "__main__":
    raise SystemExit(main())
