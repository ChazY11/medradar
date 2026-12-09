"""把新扫描器写入的 `processing_state` 统一成仓库常量，并归一历史行。

第 180 轮实测
-------------
写入方有三套词表：

    AI_PENDING  53,684（老流水线）
    PUBLISHED   12,973（老流水线，已发布 → 引擎可见）
    RAW            379
    processed      799（我这两轮的新扫描器 —— **不在任何常量表里**）

`medradar/radar/engine.py` 只读 `PROC_RAW / PROC_CLASSIFIED / PROC_LINKED` 去推进，最终置 `PROC_PUBLISHED`，
而对外查询要求 `processing_state='PUBLISHED' AND observation_status='ACTIVE'`。

所以新车道写 `processed` 的后果与 `active` 那次一样：**观测进库了、事件进库了，产品面上看不到这几条源**。
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from medradar.radar.records import PROC_PUBLISHED, PROCESSING_STATES, STATUS_ACTIVE  # noqa: E402

#: 旧词表 → 仓库常量。`processed` 是第 180 轮要清掉的非法值。
LEGACY = {"processed": PROC_PUBLISHED, "Active": STATUS_ACTIVE}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="normalise_observation_state")
    parser.add_argument("--db", default="/srv/medradar/data/radar/radar.db")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)

    connection = sqlite3.connect(args.db, timeout=120)
    try:
        states = dict(connection.execute(
            "SELECT processing_state, COUNT(*) FROM observation GROUP BY 1").fetchall())
        print(f"  processing_state 现状: {states}")
        illegal = {state: count for state, count in states.items() if state not in PROCESSING_STATES}
        print(f"  合法集合（records.PROCESSING_STATES）: {len(PROCESSING_STATES)} 个")
        for state, count in sorted(illegal.items(), key=lambda kv: -kv[1]):
            target = LEGACY.get(state)
            print(f"    非法值 {state!r} · {count} 行 → " + (f"{target}" if target else "无映射，需人工决定"))
        if not illegal:
            print("  没有非法值")
            return 0
        if not args.apply:
            print("  dry：未改动（加 --apply 才写）")
            return 0

        for state in illegal:
            target = LEGACY.get(state)
            if not target:
                print(f"    跳过 {state!r}（无映射）")
                continue
            connection.execute(
                "UPDATE observation SET processing_state = ? WHERE processing_state = ?", (target, state))
        connection.commit()
        after = dict(connection.execute(
            "SELECT processing_state, COUNT(*) FROM observation GROUP BY 1").fetchall())
        print(f"  改后: {after}")
        visible = connection.execute(
            "SELECT COUNT(*) FROM observation WHERE processing_state=? AND observation_status=?",
            (PROC_PUBLISHED, STATUS_ACTIVE)).fetchone()[0]
        print(f"  引擎可见（PUBLISHED + ACTIVE）: {visible} 行")
        return 0
    finally:
        connection.close()


if __name__ == "__main__":
    sys.exit(main())
