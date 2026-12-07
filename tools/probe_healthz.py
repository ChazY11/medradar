#!/usr/bin/env python3
"""在 healthz 失败的那一秒抓现场，而不是事后猜。

为什么需要它（硬化工期第 6 轮）
------------------------------
上一轮我把「healthz 连续 6 分钟失败 → watchdog 重启」归因为「箱子超卖」。60 秒差分把这个说法否了：
全机只用了 **0.28 核（2 核的 14%）**、web cgroup **限流 0 次**。所以那不是 CPU 争用，是应用自己停住了 ——
而事后的 `py-spy dump` 抓不到，因为重启已经把它清掉。

这个探针每 2 秒问一次 `/healthz`；一旦某次超过 `--slow` 秒或失败，就**当场**采三样东西：
1. `py-spy dump`（所有线程栈，看事件循环卡在哪个调用里）；
2. cgroup 的 cpu.stat 与线程状态（排除"被限流"）；
3. `ss` 的监听与连接数（排除"没在 accept"）。

用法：
    python3 tools/probe_healthz.py --seconds 300 --out /tmp/probe.log
    python3 tools/probe_healthz.py --seconds 300 --out /tmp/probe.log --py-spy /srv/medradar/radar-venv/bin/py-spy
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


def _sh(command: list[str], timeout: float = 30.0) -> str:
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        return (done.stdout or "") + (done.stderr or "")
    except Exception as error:  # noqa: BLE001 - 探针自己的失败不能终止探针
        return f"（{type(error).__name__}: {error}）"


def _cgroup(pid: str) -> str:
    try:
        group = Path(f"/proc/{pid}/cgroup").read_text(encoding="utf-8").splitlines()[0].split(":")[-1]
    except Exception:
        return "（读不到 cgroup）"
    out = [f"cgroup {group}"]
    for name in ("cpu.stat", "memory.current", "memory.max"):
        path = Path(f"/sys/fs/cgroup{group}/{name}")
        try:
            out.append(f"  {name}: {' '.join(path.read_text(encoding='utf-8').split())}")
        except Exception:
            out.append(f"  {name}: 读不到")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="probe_healthz")
    parser.add_argument("--base", default="http://127.0.0.1:8791")
    parser.add_argument("--seconds", type=float, default=120.0)
    parser.add_argument("--interval", type=float, default=2.0)
    parser.add_argument("--slow", type=float, default=1.5, help="超过这个秒数就抓现场")
    parser.add_argument("--out", default="/tmp/probe_healthz.log")
    parser.add_argument("--py-spy", default="py-spy")
    args = parser.parse_args(argv)

    log = Path(args.out).open("a", encoding="utf-8")
    started = time.time()
    samples = 0
    catches = 0
    worst = 0.0

    def note(line: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        log.write(f"[{stamp}] {line}\n")
        log.flush()

    note(f"probe start base={args.base} seconds={args.seconds} slow>{args.slow}s")
    while time.time() - started < args.seconds:
        samples += 1
        began = time.time()
        error = ""
        try:
            with urllib.request.urlopen(f"{args.base}/healthz", timeout=max(args.slow + 6, 8)) as response:
                response.read(64)
                code = response.status
        except Exception as problem:  # noqa: BLE001
            code = 0
            error = f"{type(problem).__name__}: {problem}"
        elapsed = time.time() - began
        worst = max(worst, elapsed)
        if code != 200 or elapsed > args.slow:
            catches += 1
            note(f"CATCH code={code} elapsed={elapsed:.2f}s error={error}")
            pid = _sh(["pgrep", "-f", "medradar.product.web --host 127.0.0.1 --port 8791"]).strip().splitlines()
            pid = pid[0] if pid else ""
            note(f"  pid={pid or '（没有进程！）'}")
            if pid:
                note("  --- thread states ---")
                states = _sh(["bash", "-lc",
                              f"for t in /proc/{pid}/task/*; do "
                              f"echo \"$(awk '{{print $3}}' $t/stat 2>/dev/null) $(cat $t/comm 2>/dev/null)\"; done | sort | uniq -c | sort -rn"])
                for line in states.splitlines()[:8]:
                    note(f"    {line.strip()}")
                note("  --- cgroup ---")
                for line in _cgroup(pid).splitlines():
                    note(f"    {line}")
                note("  --- listen/estab ---")
                note(f"    {_sh(['bash', '-lc', 'ss -lnt \"( sport = :8791 )\" | tail -n +2 | wc -l']).strip()} listen, "
                     f"{_sh(['bash', '-lc', 'ss -tn state established \"( sport = :8791 )\" | tail -n +2 | wc -l']).strip()} established")
                note("  --- py-spy ---")
                dump = _sh([args.py_spy, "dump", "--pid", pid], timeout=45)
                for line in dump.splitlines()[:45]:
                    note(f"    {line}")
        time.sleep(max(0.0, args.interval - (time.time() - began)))

    note(f"probe done samples={samples} catches={catches} worst={worst:.2f}s")
    log.close()
    print(f"  samples={samples} catches={catches} worst={worst:.2f}s log={args.out}")
    return 0 if catches == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
