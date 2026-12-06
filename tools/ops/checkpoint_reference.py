#!/usr/bin/env python3
"""对参考库做一次 WAL 检查点并报告结果。

背景（Round 109）：一个 12-05 11:18 起就没退出的 `python -` 探测进程持着参考库的读快照，CPU 20 小时 28 分，
并把 WAL 顶到 **1.1 GB**——长事务让检查点无法回收。杀掉之后需要显式做一次 checkpoint 才算收尾。
"""
import os
import sqlite3

PATH = "/srv/medradar/reference_slim.db"


def size(path: str) -> str:
    try:
        return f"{os.path.getsize(path) / 1024 / 1024:.1f} MB"
    except OSError:
        return "不存在"


print(f"  检查点前  主库 {size(PATH)} · WAL {size(PATH + '-wal')}")

conn = sqlite3.connect(PATH, timeout=30)
try:
    mode = conn.execute("PRAGMA journal_mode").fetchone()[0]
    result = conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    print(f"  journal_mode={mode} · checkpoint(TRUNCATE) 返回 {result}")
    print("  （返回三列：busy, log 帧数, checkpointed 帧数；busy=0 表示没有读者挡住）")
finally:
    conn.close()

print(f"  检查点后  主库 {size(PATH)} · WAL {size(PATH + '-wal')}")
