"""命令行入口：查看/推进/复位"按节奏跑"的计数器。

判定逻辑在 `medradar/intelligence/events/cadence.py`（库侧），这里只是壳——
这样扫描车道和命令行用的是**同一份**实现，不会两处各有各的语义。

    python tools/ops/source_cadence.py --show
    python tools/ops/source_cadence.py --check cninfo_companies --every 3 --repeat 7
    python tools/ops/source_cadence.py --reset cninfo_companies
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from medradar.intelligence.events import cadence
from medradar.intelligence.events.repair_debt import inspect_repair_debt


def read_config(path: Path) -> dict | None:
    """读 `name = 3` 形式的配置。**只用极简解析**：不依赖 `tomllib`（3.11+），也不引第三方库。

    `.toml` 而不是 `.json`：仓库的 licence 治理要求 `.json` 数据文件登记清单，
    而这是一个配置文件，不是数据。
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    config: dict = {}
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key, value = key.strip(), value.strip()
        try:
            config[key] = int(value)
        except ValueError:
            continue
    return config or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="source_cadence")
    parser.add_argument("--base", default="", help="雷达数据目录（默认取 MEDRADAR_RADAR_DIR）")
    parser.add_argument("--show", action="store_true")
    parser.add_argument("--check", default="")
    parser.add_argument("--every", type=int, default=3)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--reset", default="")
    parser.add_argument("--plan", action="store_true", help="按配置预览本轮每个源跑不跑（**不推进计数**）")
    parser.add_argument("--config", default="deploy/intel/cadence.toml")
    parser.add_argument("--gate", default="",
                        help="给壳脚本用的闸门：读配置决定这个源本轮跑不跑。退出码 0=跑 · 3=跳过")
    parser.add_argument("--store", default="", help="radar.db；repair-debt 探针只读此库")
    parser.add_argument("--repair-debt", action="store_true",
                        help="cadence 想跳过时检查可重建的存量债；有债则本轮强制跑并留痕")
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

    if args.gate:
        config = read_config(Path(args.config)) or {}
        every = int(config.get(args.gate, 1))
        force_reason = ""
        if args.repair_debt and every > 1:
            store = args.store or str(path.parent.parent / "radar.db")
            try:
                debt = inspect_repair_debt(store, args.gate)
                if debt["repairable_rows"] > 0:
                    rules = ",".join(f"{key}={value}" for key, value in debt["rules"].items())
                    force_reason = f"{debt['repairable_rows']} rows; {rules}"
            except Exception as exc:  # gate failure = run, matching the shell contract
                force_reason = f"probe failed: {type(exc).__name__}"
        decision, note = cadence.should_run(args.gate, every=every, path=path,
                                             force_reason=force_reason)
        print(f"  {note}")
        return 0 if decision else 3

    if args.plan:
        config_path = Path(args.config)
        config = read_config(config_path)
        if config is None:
            print(f"  配置读不出来：{config_path}")
            return 2
        print(f"  计划（预览，不推进计数）· 配置 {config_path}")
        for name, every in sorted(config.items()):
            if name.startswith("_"):
                continue
            decision, note = cadence.peek(name, every=int(every), path=path)
            print(f"    {'跑  ' if decision else '跳过'} · {note}")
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
