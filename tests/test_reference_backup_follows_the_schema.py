"""A schema change makes the newest backup unusable — and nothing looked for a week.

第 316 轮实测（生产 selfcheck）：

    [FAIL] reference backup  fail: 最新备份 reference-20261210T234541Z.db 缺 1 张表，
             恢复不出当前 schema：fda_letter_fact

`fda_letter_fact` 是 2026-12-11 之后新建的表。备份定时器 `medradar-reference-backup.timer`
是**每周日 02:52** 跑一次，而 `tools/backup_reference.py` 早就写了
`--if-schema-changed`（"只在 schema 与最新备份不同时才取新副本"）——**没人调用它**。
于是这条红线最多能挂 7 天，而它守的是"这台部署能不能恢复"。

修法：把 `--if-schema-changed` 接进两小时一次的扫描链。跳过时只比对 schema（毫秒级），
需要时才整库快照（~40 s / 3.7 GB）。

这条测试守两件事：
1. 扫描脚本里确实有这一步，且用了 `--if-schema-changed`（不是无条件整库拷贝——那会每两小时复制 3.7 GB）；
2. 工具仍然提供这个开关（别在重构里把它删了）。
"""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCAN = ROOT / "deploy" / "intel" / "scan_events.sh"
TOOL = ROOT / "tools" / "backup_reference.py"


def test_the_scan_chain_asks_for_a_snapshot_when_the_schema_changed():
    text = SCAN.read_text(encoding="utf-8")
    assert "reference_backup" in text
    line = next(row for row in text.splitlines() if "reference_backup" in row)
    assert "--if-schema-changed" in line, line


def test_it_is_not_an_unconditional_copy():
    """无条件 `take` 每两小时复制一次 3.7 GB——那不是保护，是自伤。"""
    text = SCAN.read_text(encoding="utf-8")
    line = next(row for row in text.splitlines() if "reference_backup" in row)
    assert "--if-schema-changed" in line
    assert "backup_reference.py" in line


def test_the_tool_still_offers_the_switch():
    text = TOOL.read_text(encoding="utf-8")
    assert "--if-schema-changed" in text
    assert "newest_schema_differs" in text


def test_it_keeps_one_snapshot_not_two():
    """第 316 轮实测：每份 3.7 GB，`--keep 2` + 现库 3.8 GB + 夜间重建 ~3 GB 放不进 59 GB 的盘。
    实测：留两份时可用空间掉到 1.6 GB（`disk headroom` 转红）；删掉旧那份回到 5.1 GB。
    恢复只需要**一份能恢复当前 schema 的**。"""
    text = SCAN.read_text(encoding="utf-8")
    line = next(row for row in text.splitlines() if "reference_backup" in row)
    assert "--keep 1" in line, line
