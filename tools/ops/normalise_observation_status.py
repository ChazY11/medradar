"""把 `observation_status` 统一成仓库既有常量 `records.STATUS_ACTIVE`（大写 `ACTIVE`）。

为什么必须统一（第 180 轮实测）
------------------------------
* 老流水线（`medradar/radar/records.py`、`medradar/data_pipeline/model.py`）写 **66,636** 行 `ACTIVE`；
* 我这两轮新写的扫描器写 **799** 行 `active`；
* `medradar/radar/engine.py` 过滤 `observation_status='ACTIVE'`——**只认大写**。

结果：cninfo（61）、mhra（11）、mpo/odt（20）、health_canada（3）、patents（400）这些观测对引擎**不可见**，
也就是"接进来了、写进去了、产品面上没有"。反过来，任何按 `='active'` 过滤的查询又看不见老的 66,636 行。

两套写法各自半盲，比任何一方单独都糟。这里统一到既有常量。
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

CANONICAL = "ACTIVE"
VARIANTS = ("active", "Active")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="normalise_observation_status")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    connection = sqlite3.connect(args.db, timeout=120)
    try:
        before = dict(connection.execute(
            "SELECT observation_status, COUNT(*) FROM observation GROUP BY 1").fetchall())
        print(f"  现状: {before}")
        total = sum(before.values())
        upper = before.get(CANONICAL, 0)
        print(f"  统一目标 {CANONICAL}: 已有 {upper} / {total}（{100.0 * upper / total:.1f}%）")

        plan = {variant: before.get(variant, 0) for variant in VARIANTS if before.get(variant)}
        for variant, count in plan.items():
            print(f"    要改: {variant!r} → {CANONICAL!r} · {count} 行")
        if not plan:
            print("  已经是统一状态，无需改动")
            return 0
        if not args.apply:
            print("  dry：未改动（加 --apply 才写）")
            return 0

        for variant in plan:
            connection.execute(
                "UPDATE observation SET observation_status = ? WHERE observation_status = ?",
                (CANONICAL, variant))
        connection.commit()
        after = dict(connection.execute(
            "SELECT observation_status, COUNT(*) FROM observation GROUP BY 1").fetchall())
        print(f"  改后: {after}")
        engine_visible = connection.execute(
            "SELECT COUNT(*) FROM observation WHERE observation_status = ?", (CANONICAL,)).fetchone()[0]
        print(f"  引擎可见（'ACTIVE'）: {engine_visible} 行")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(main())
