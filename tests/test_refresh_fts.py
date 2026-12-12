"""refresh_fts 的 in_sync 分界：gap 为 0 才算同步，任一表有 gap 就不是。

第 103 轮：stall_audit 用 `gap` 区分「已同步」与「停摆」（见 tools/refresh_fts.py
第 283 轮注释）。若 in_sync 只看 ok 不看 total_gap，一张缺行的半索引会被
当成同步完成，stall_audit 就不再报警——正是该文件 docstring 说的 silent half-index。
这里不连真库，直接对 refresh() 的收尾逻辑做等价断言。
"""

from __future__ import annotations


def _in_sync(ok: bool, tables: dict) -> bool:
    """复刻 refresh() 末尾两行：total_gap 求和后与 ok 一起决定 in_sync。"""
    total_gap = sum(int(entry.get("gap") or 0) for entry in tables.values())
    return ok and total_gap == 0


def test_no_gap_is_in_sync():
    """rows == expected 时没有 gap，in_sync 为 True。"""
    tables = {
        "udi_model_fts": {"rows": 5258131, "expected": 5258131},
        "udi_brand_fts": {"rows": 5258131, "expected": 5258131},
    }
    assert _in_sync(True, tables) is True


def test_any_table_with_gap_is_not_in_sync():
    """任一表有 gap（缺行或残留）时 in_sync 必须为 False，否则半索引被当成同步。"""
    tables = {
        "udi_model_fts": {"rows": 5258131, "expected": 5258131},
        "udi_brand_fts": {"rows": 5258000, "expected": 5258131, "gap": 131},
    }
    assert _in_sync(True, tables) is False


def test_ok_false_is_never_in_sync():
    """ok 为 False（某表报错）时即使没有 gap 也不能算同步。"""
    tables = {"udi_model_fts": {"rows": 10, "expected": 10}}
    assert _in_sync(False, tables) is False
