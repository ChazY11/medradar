"""测量闸门：**等系统安静下来再测**，别在别人的扫描里读自己的数。

为什么要有这个东西（三次实测代价）
--------------------------------
| 场合 | 我读到的 | 真相 |
|---|---|---|
| 第 186 轮 | `import ledger` 88–196 ms | 当时扫描链正跑 12 个源；空闲后 77 ms |
| 第 191 轮 | 引擎可见 13,365 → 12,965（**−400**） | 读的时候扫描正在写库；静态读仍是 13,365 |
| 第 183 轮 | 「走不到」15,529 / 18,924 | 两个不同目录的检出（缺 `.github/`） |

三次都是**同一个形状**：一个数配错了题。前两次是「在负载中测量」，第三次是「在错误的检出上测量」。
检出问题已经在 `reachability.py` 里显式警告；负载问题由这个闸门负责。

做法
----
1. 等：直到没有扫描进程、且 1 分钟负载低于阈值连续 N 秒；
2. 跑：执行给定的命令，记录实际耗时；
3. 说：如果在超时内没等到安静，**照跑但明确标注「非静默测量」**——不假装安静。

用法：
    python tools/ops/measure_guard.py -- python tools/ops/latency_report.py --db …
    python tools/ops/measure_guard.py --max-load 1.0 --wait 120 -- python -c "…"
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

#: 会写库、会占 CPU 的进程特征。命中任意一个就说明系统不安静。
BUSY_MARKERS = ("scan_events.sh", "scan_regulatory.py", "scan_cninfo.py", "scan_hkex.py",
                "scan_patents.py", "scan_procurement.py", "scan_mhra.py", "scan_rss_media.py",
                "scan_commercial_events.py", "company_index.py", "deploy.py")


def _busy_processes() -> list[str]:
    """在 /proc 里找忙碌进程；非 Linux 返回空（Windows 上没有这层保护，靠负载判断）。"""
    if not Path("/proc").is_dir():
        return []
    found: list[str] = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            cmdline = (entry / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "replace")
        except OSError:
            continue
        if any(marker in cmdline for marker in BUSY_MARKERS) and str(os.getpid()) not in cmdline:
            found.append(cmdline.strip()[:90])
    return found


def _load1() -> float:
    try:
        return os.getloadavg()[0]
    except (OSError, AttributeError):
        return 0.0


def wait_quiet(*, max_load: float, wait_seconds: float, quiet_for: float = 4.0) -> tuple[bool, list[str]]:
    deadline = time.time() + wait_seconds
    since: float | None = None
    while time.time() < deadline:
        busy = _busy_processes()
        load = _load1()
        if not busy and load <= max_load:
            since = since or time.time()
            if time.time() - since >= quiet_for:
                return True, []
        else:
            since = None
        time.sleep(1.0)
    return False, _busy_processes()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="measure_guard")
    parser.add_argument("--max-load", type=float, default=1.5)
    parser.add_argument("--wait", type=float, default=180.0)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)

    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        print("  用法：measure_guard.py -- <命令…>")
        return 2

    quiet, busy = wait_quiet(max_load=args.max_load, wait_seconds=args.wait)
    if quiet:
        print(f"  系统安静（load1 {_load1():.2f} ≤ {args.max_load}，无扫描进程）")
    else:
        print(f"  ! 非静默测量：等待 {args.wait:.0f}s 后仍忙（load1 {_load1():.2f}）")
        for line in busy[:3]:
            print(f"      {line}")
        print("      这个数**不可与空闲时的数直接比较**，引用时必须标注。")

    started = time.perf_counter()
    result = subprocess.run(command, check=False)
    elapsed = time.perf_counter() - started
    print(f"  耗时 {elapsed * 1000:.0f} ms · 退出码 {result.returncode} · {'安静' if quiet else '**非静默**'}")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
