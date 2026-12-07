"""在**独立进程**里建快照并落盘，让 web 进程永远不用为它持 GIL。

为什么（硬化工期第 8 轮，K-51）
--------------------------------
前几轮把等待、刷新、落盘都改过了，实测仍会冻住：只要有一次重建在 web 进程里跑，
`json.loads` 的 C 实现就持有解释器锁，`/healthz`（async、不碰库）也答不出来——
实测 `tech-map` 的 503 在被冻住的循环里拖到 12.9 秒才发出。落盘只降低了**频率**（34.79s → 2.63s 命中），
没有消除**冻结**本身。

这个模块把重建搬到一个子进程里：父进程只负责（1）起子进程、（2）等一个短的预算、（3）从磁盘读 pickle（2.63 秒）。
子进程持的是它自己的 GIL；父进程的事件循环全程可跑。

用法：
    python -m medradar.tkg.snapshot_job --db /path/graph.db [--known X] [--valid Y]
退出码 0 = 写好了；其它 = 没写成（父进程会照常回落到「下次再试」）。
"""
from __future__ import annotations

import argparse
import sys
from typing import Any


def build_to_disk(db_path: str, known: str | None = None, valid: str | None = None) -> bool:
    """建一次快照并写进磁盘缓存。返回是否写成。"""
    from .query import TKGQuery, _file_identity, _snapshot_disk_store
    from .store import TKGStore

    identity = _file_identity(db_path)
    if identity is None:
        return False
    store = TKGStore(db_path, read_only=True)
    try:
        query = TKGQuery(store)
        snapshot = query.snapshot(known_at=known, valid_at=valid)
        _snapshot_disk_store(db_path, identity, known, valid, snapshot)
        return True
    finally:
        close = getattr(store, "close", None)
        if callable(close):
            close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="medradar.tkg.snapshot_job")
    parser.add_argument("--db", required=True)
    parser.add_argument("--known", default=None)
    parser.add_argument("--valid", default=None)
    args = parser.parse_args(argv)
    try:
        ok = build_to_disk(args.db, args.known, args.valid)
    except Exception as error:  # noqa: BLE001 - 子进程失败不该留下半成品
        print(f"snapshot_job failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 1
    return 0 if ok else 2


if __name__ == "__main__":
    sys.exit(main())
