#!/usr/bin/env python3
"""What stands between this host and a stable public HTTPS address, measured piece by piece.

Measured 2026-11-30 (round 3 of the second 200):

    INPUT policy        ACCEPT
    ufw                 inactive
    YJ-FIREWALL-INPUT   **0 ACCEPT rules**; only REJECTs aimed at port 22 from a list of specific addresses
    listeners           0.0.0.0:22, *:9787, *:9788 - nothing on 80/443
    cloudflared         installed; ngrok / tailscale / zrok / bore not installed

So the block is **not** on this host: a listener on 443 would be accepted locally, and the reason it is unreachable
from outside is the Lighthouse console firewall (measured 2026-11-24: four combinations of 80/443 and a third-party
datacentre all timed out while ssh answered). That turns "we need a stable address" into one toggle.

    python3 tools/access_paths.py
    python3 tools/access_paths.py --json

Each path reports what it needs and whether that need is already met. `needs-console` is a click in the cloud console,
`needs-token` is one string from a free account, `needs-domain` is a purchase - three very different asks, and the
point of this tool is to stop them being made as one vague request.
"""

from __future__ import annotations

import argparse
import json
import shutil
import socket
import subprocess
from typing import Any

PUBLIC_IP_HINT = "170.106.142.49"

#: (key, label, what it needs, how long that takes, does it keep the gate?)
PATHS: tuple[tuple[str, str, str, str, str], ...] = (
    ("open443", "在 Lighthouse 控制台开放 443，本机起 TLS",
     "一次控制台操作（放行 TCP 443）", "几分钟",
     "是 —— 门禁仍在应用层，证书由本机管理"),
    ("ngrok-static", "ngrok 免费静态域名（*.ngrok-free.app）",
     "一个 authtoken（免费账号）", "几分钟",
     "是 —— 隧道只转发，门禁不变"),
    ("cf-named", "Cloudflare 命名隧道 + 自有域名",
     "一个域名 + Cloudflare 账号 token", "域名解析生效需数分钟到数小时",
     "是"),
    ("tailscale-funnel", "Tailscale Funnel（*.ts.net）",
     "一个 tailnet（免费账号）", "几分钟",
     "是"),
    ("free-relay", "免费中转（localhost.run / trycloudflare，现状）",
     "无需任何凭据", "已有",
     "是 —— 但地址会周期性轮换，旧地址回 502"),
)


def _run(argv: list[str]) -> tuple[str, bool]:
    """(stdout, readable). `readable=False` means the command failed - NOT "there is nothing there".

    Measured 2026-11-30: run as the service user, `iptables -L` prints permission-denied to stderr, so the first
    version of this tool reported "INPUT 策略 ? · YJ 链 ACCEPT 0 条", which reads as "the firewall is empty" when the
    truth was "we cannot see the firewall". Zero and unknown are different answers.
    """
    try:
        finished = subprocess.run(argv, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return "", False
    return finished.stdout, finished.returncode == 0 and bool(finished.stdout.strip())


def local_state() -> dict[str, Any]:
    """Everything on this side of the cloud firewall, measured rather than assumed."""
    input_text, input_ok = _run(["iptables", "-L", "INPUT", "-n"])
    policy = ""
    for line in input_text.splitlines():
        if line.startswith("Chain INPUT") and "policy" in line:
            policy = line.split("policy", 1)[1].strip().rstrip(")")
            break
    chain_text, chain_ok = _run(["iptables", "-L", "YJ-FIREWALL-INPUT", "-n"])
    accepts = sum(1 for line in chain_text.splitlines() if line.strip().startswith("ACCEPT"))
    rejects_22 = sum(1 for line in chain_text.splitlines() if "REJECT" in line and "dpt:22" in line)
    listeners = []
    for line in _run(["ss", "-ltn"])[0].splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 4:
            listeners.append(parts[3])
    public_listeners = sorted(a for a in listeners
                              if not a.startswith(("127.", "[::1]", "Local")))
    binaries = {name: shutil.which(name) for name in
                ("cloudflared", "ngrok", "tailscale", "zrok", "bore", "caddy", "nginx")}
    return {"firewall_readable": bool(input_ok or chain_ok), "input_policy": policy,
            "chain_accepts": accepts, "chain_rejects_22": rejects_22,
            "public_listeners": public_listeners,
            "has_443_listener": any(a.endswith(":443") for a in public_listeners),
            "has_80_listener": any(a.endswith(":80") for a in public_listeners),
            "binaries": {k: bool(v) for k, v in binaries.items()}}


def readiness(key: str, state: dict[str, Any]) -> tuple[str, str]:
    """(verdict, reason) for one path, from what is measurable on this side."""
    if key == "open443":
        if not state.get("has_443_listener"):
            return "needs-console", "本机没有 443 监听；INPUT 策略已放行，缺的是控制台放行 + 起 TLS"
        if not (state["binaries"].get("caddy") or state["binaries"].get("nginx")):
            return "needs-tls", "443 在听但没有 caddy/nginx 终结 TLS"
        return "ready", "443 监听已存在"
    if key == "ngrok-static":
        if state["binaries"].get("ngrok"):
            return "needs-token", "ngrok 已安装，缺 authtoken"
        return "needs-binary+token", "未安装 ngrok；装好后仍需要一个 authtoken"
    if key == "cf-named":
        if state["binaries"].get("cloudflared"):
            return "needs-domain", "cloudflared 已安装；命名隧道需要一个域名与账号 token"
        return "needs-binary+domain", "未安装 cloudflared"
    if key == "tailscale-funnel":
        if state["binaries"].get("tailscale"):
            return "needs-token", "tailscale 已安装，缺登录"
        return "needs-binary+token", "未安装 tailscale"
    return "in-use", "当前正在用的就是这一条"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    state = local_state()
    rows = []
    for key, label, needs, timecost, gate in PATHS:
        verdict, reason = readiness(key, state)
        rows.append({"key": key, "label": label, "needs": needs, "time": timecost,
                     "keeps_gate": gate, "verdict": verdict, "reason": reason})

    if args.json:
        print(json.dumps({"local": state, "paths": rows}, ensure_ascii=False, indent=2))
        return 0

    print("  本机实测：")
    if not state["firewall_readable"]:
        print("    防火墙：读不到（需要 root；这不是\"没有规则\"）")
    else:
        print(f"    INPUT 策略 {state['input_policy'] or '?'} · "
              f"YJ 链 ACCEPT {state['chain_accepts']} 条 / REJECT(22) {state['chain_rejects_22']} 条")
    print(f"    对外监听: {', '.join(state['public_listeners']) or '无'} · "
          f"443 {'在听' if state['has_443_listener'] else '没在听'} · "
          f"80 {'在听' if state['has_80_listener'] else '没在听'}")
    installed = [k for k, v in state["binaries"].items() if v]
    print(f"    已装: {', '.join(installed) or '无'}")
    print()
    print(f"  {'路径':<34} {'判定':<18} 需要")
    for row in rows:
        print(f"  {row['label'][:34]:<34} {row['verdict']:<18} {row['needs'][:38]}")
    print()
    print("  最省事的一条（依据需以 root 复测）：本机没有挡 443（INPUT 是 ACCEPT，YJ 链只 REJECT 特定 IP 的 22，"
          "那是腾讯对 SSH 爆破的封禁），所以在云控制台放行 TCP 443 之后，起一个带证书的监听即可——"
          "门禁与只读约束都在应用层，不随入口改变。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
