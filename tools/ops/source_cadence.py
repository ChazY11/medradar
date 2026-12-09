"""命令行入口：查看/推进/复位"按节奏跑"的计数器。

判定逻辑在 `medradar/intelligence/events/cadence.py`（库侧），这里只是壳——
这样扫描车道和命令行用的是**同一份**实现，不会两处各有各的语义。

    python tools/ops/source_cadence.py --show
    python tools/ops/source_cadence.py --check cninfo_companies --every 3 --repeat 7
    python tools/ops/source_cadence.py --reset cninfo_companies
"""

from __future__ import annotations

import argparse
import sys

from medradar.intelligence.events import cadence


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="source_cadence")
    parser.add_argument("--base", default="", help="雷达数据目录（默认取 MEDRADAR_RADAR_DIR）")
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--check", default="")
    parser.add_argument("--every", type=int, default=3)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--reset", default="")
    args = parser.parse_args(argv)

    path = cadence.store_path(args.base or None)

    if args.show:
        state = cadence.load(path)
        print(f"  {path}")
        for name in sorted(state):
            entry = state[name]
            print(f"    {name:24s} 第 {entry.get('round')} 轮 · 上次 {entry.get('last_decision')} · {entry.get('last_at')}")
        if not state:
            print("    （空）")
        return 0

    if args.reset:
        state = cadence.load(path)
        state.pop(args.reset, None)
        print(f"  已清零 {args.reset} · 写入{'成功' if cadence.save(path, state) else '失败'}")
        return 0

    if args.check:
        for index in range(1, max(1, args.repeat) + 1):
            decision, note = cadence.should_run(args.check, every=args.every, path=path)
            print(f"  第 {index} 次: {'run' if decision else 'skip'} · {note}")
        return 0

    print("  用法：--show | --check NAME --every N [--repeat K] | --reset NAME")
    return 2


if __name__ == "__main__":
    sys.exit(main())
