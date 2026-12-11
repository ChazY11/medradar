#!/usr/bin/env python3
"""One command that asks "can this machine still be told the truth?" about all three indicators.

**为什么要把三块合成一个入口。** R55-R60 给三块指标各自做了反向检验（覆盖率、产出速率、上游滞后），但它们是三个
工具、三行命令、三份结果文件。于是「今天这三块还都能触发吗」这个问题**没有任何一个地方会回答**——而它恰好是
所有其它数字的前提。

实测 2026-12-11（各块单独跑，合计约 2 分 40 秒；主要开销是 1.2 GB 台账的顺序副本）：

    coverage  4/4 分支触发      （R55-R58）
    supply    4/4 分支触发      （R59）
    upstream  4/4 分支触发      （R60）

一次跑完，写一个 `indicators_proof.json`，任一块有分支没触发就以非零码退出。健康检查读这份文件，于是
「指标还能不能信」变成一条**每天自答**的问题，而不是靠人记得去跑。

用法（定时器执行的就是第一条）：

    python tools/ops/prove_indicators.py --write /srv/medradar/data/radar/indicators_proof.json
    python tools/ops/prove_indicators.py --only coverage        # 只跑一块，调试用
    python tools/ops/prove_indicators.py --json
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Round 761 (R61). 直接运行脚本时 Python 把**脚本目录**放进 `sys.path`（这里是 `tools/ops`），
# 于是 `from tools.ops.x import y` 会 `ModuleNotFoundError: No module named 'tools'`——R54 已经踩过一次
# （那次是 `except` 把失败吞成了空字典）。这个聚合入口确实要 import 三个兄弟工具，所以把检出根目录显式
# 加进来；这也是它唯一的例外，其余工具一律从包里取共享知识。
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

DEFAULT_DB = "/srv/medradar/data/radar/radar.db"
DEFAULT_PROBE = "/srv/medradar/data/radar/upstream_lag.json"
DEFAULT_COVERAGE_PROOF = "/srv/medradar/data/radar/coverage_proof.json"


def run(*, db: str = DEFAULT_DB, probe: str = DEFAULT_PROBE,
        coverage_proof: str = DEFAULT_COVERAGE_PROOF,
        only: str | None = None) -> dict:
    """Run every indicator's proof and return the combined verdict."""
    from tools.ops.source_throughput import prove_verdicts as prove_supply
    from tools.ops.upstream_lag import prove_verdicts as prove_upstream
    from tools.ops.verification_coverage import prove_verdicts as prove_coverage

    indicators: dict[str, dict] = {}
    wanted = {"coverage", "supply", "upstream"}

    if not only or only == "coverage":
        try:
            results = prove_coverage(db)
            indicators["coverage"] = {"branches": results,
                                      "all_fired": all(item["ok"] for item in results),
                                      "missing": [item["branch"] for item in results if not item["ok"]]}
        except Exception as error:  # noqa: BLE001 - a proof that cannot run is a finding, not a crash
            indicators["coverage"] = {"branches": [], "all_fired": False,
                                      "missing": [], "error": type(error).__name__}
    if not only or only == "supply":
        try:
            results = prove_supply(db)
            indicators["supply"] = {"branches": results,
                                    "all_fired": all(item["ok"] for item in results),
                                    "missing": [item["branch"] for item in results if not item["ok"]]}
        except Exception as error:  # noqa: BLE001
            indicators["supply"] = {"branches": [], "all_fired": False,
                                    "missing": [], "error": type(error).__name__}
    if not only or only == "upstream":
        try:
            results = prove_upstream(probe)
            indicators["upstream"] = {"branches": results,
                                      "all_fired": all(item["ok"] for item in results),
                                      "missing": [item["branch"] for item in results if not item["ok"]]}
        except Exception as error:  # noqa: BLE001
            indicators["upstream"] = {"branches": [], "all_fired": False,
                                      "missing": [], "error": type(error).__name__}

    assert set(indicators) <= wanted
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "all_fired": all(item["all_fired"] for item in indicators.values()),
        "indicators": indicators,
        # 一个指标「没证明过」和「证明失败」是两件事：这里只列**证明失败**的，缺失的由 `all_fired` 与
        # `indicators` 的键集体现。
        "failed": [name for name, item in indicators.items() if not item["all_fired"]],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--probe", default=DEFAULT_PROBE)
    parser.add_argument("--write", default=None,
                        help="把合并结果写到这里（健康检查读它）")
    parser.add_argument("--only", choices=("coverage", "supply", "upstream"), default=None)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    report = run(db=args.db, probe=args.probe, only=args.only)
    if args.write:
        try:
            Path(args.write).write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
        except OSError as error:
            import os

            print(f"  写不进 {args.write}（uid={os.getuid()}）：{type(error).__name__}。"
                  f"这个文件应该由运行它的服务用户拥有（chown <服务用户> {args.write}）。")
            return 2
        print(f"  结果已写入 {args.write}")
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"指标可信度 · {report['checked_at']}")
        for name, item in report["indicators"].items():
            fired = sum(1 for branch in item["branches"] if branch["ok"])
            total = len(item["branches"])
            mark = "ok  " if item["all_fired"] else "MISS"
            extra = f"  error={item['error']}" if item.get("error") else ""
            missing = f"  未触发={item['missing']}" if item["missing"] else ""
            print(f"  [{mark}] {name:<9}{fired}/{total} 分支触发{missing}{extra}")
    if not report["all_fired"]:
        print(f"  **未全部触发**：{report['failed']}——这些指标不能算数。")
        return 1
    print("  三块指标全部可触发：读它们得到的结论有依据。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
