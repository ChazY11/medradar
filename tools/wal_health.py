#!/usr/bin/env python3
"""WAL 大小与"谁持着参考库"：一个僵持的读者会把 WAL 顶大、并把 CPU 烧掉。

Round 109 的真实事故：12-05 11:18 起一个 `python -` 探测进程没退出，CPU 20 小时 28 分、参考库 WAL 涨到 **1033 MB**——
长读事务让检查点无法回收。杀掉并做一次 `wal_checkpoint(TRUNCATE)` 之后：WAL **0.0 MB**、load 3.96 → 0.95。
那次是偶然发现的，所以这里把它变成检查项。
"""
from __future__ import annotations

import os
import subprocess
import sys

WARN_MB = 200.0
PATH = "/srv/medradar/reference_slim.db"


def mb(path: str) -> float:
    try:
        return os.path.getsize(path) / 1024 / 1024
    except OSError:
        return 0.0


def holders() -> list[str]:
    """持有该库文件且不是服务本身的进程。返回 "pid 命令" 字符串。"""
    out: list[str] = []
    try:
        listing = subprocess.run(["ps", "-eo", "pid,etime,cmd"], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return out
    for line in listing.splitlines()[1:]:
        parts = line.split(None, 2)
        if len(parts) < 3:
            continue
        pid, _elapsed, cmd = parts
        if "medradar.product.web" in cmd:
            continue
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
        except OSError:
            continue
        for fd in fds:
            try:
                target = os.readlink(f"/proc/{pid}/fd/{fd}")
            except OSError:
                continue
            if target.startswith(PATH):
                out.append(f"{pid} {cmd[:70]}")
                break
    return out


def main() -> int:
    wal = mb(PATH + "-wal")
    main_db = mb(PATH)
    busy = holders()
    print(f"  主库 {main_db:.1f} MB · WAL {wal:.1f} MB · 非服务持有者 {len(busy)} 个")
    failed = False
    if wal > WARN_MB:
        print(f"  WAL 超过 {WARN_MB:.0f} MB：有长读事务挡着检查点——先找持有者，再做 wal_checkpoint(TRUNCATE)")
        failed = True
    for line in busy[:5]:
        print(f"    持有: {line}")
    if busy:
        print("  有服务之外的进程持着参考库：短命探测无妨，跑了几小时的会烧 CPU 并顶大 WAL")
        failed = True
    if not failed:
        print("  WAL 与持有者都正常")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
