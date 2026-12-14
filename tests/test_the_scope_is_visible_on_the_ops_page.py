"""R4: `/ops` 上有一块「召回范围」，且它不会因为账本缺失而让页面 500.

2026-12-14。范围一直是**看不见**的：采集按 FDA 的 `product_code` 白名单走，事件层不按它过滤，于是
「某条召回为什么没出现在雷达上」这个问题，读者只能猜。实测近 30 天：在范围 10 条、范围外 211 条。

这一块刻意只读：改范围要动环境变量并重启服务，一个点完其实没生效的按钮比没有按钮更糟。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, ".")
from medradar.radar.pages import _scope_block  # noqa: E402


def _make_ledger(root: Path, *, inside: int, outside: int) -> None:
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        """
        CREATE TABLE observation (
            observation_id INTEGER PRIMARY KEY, source TEXT, published_at TEXT);
        CREATE TABLE admission_current (
            observation_id INTEGER PRIMARY KEY, decision TEXT);
        """
    )
    rows = [("openfda_recall", "2026-12-10", "FEED")] * inside
    rows += [("openfda_recall", "2026-12-10", "EXCLUDED")] * outside
    for index, (source, published, decision) in enumerate(rows, start=1):
        connection.execute("INSERT INTO observation VALUES (?,?,?)", (index, source, published))
        connection.execute("INSERT INTO admission_current VALUES (?,?)", (index, decision))
    connection.commit()
    connection.close()


def test_the_block_states_what_the_scope_lets_through_and_what_it_blocks(tmp_path):
    _make_ledger(tmp_path, inside=10, outside=211)
    html = _scope_block(tmp_path)
    assert "召回范围" in html
    assert "在范围 10 条" in html
    assert "范围外 211 条" in html
    # 开关的名字必须出现在页面上，否则读者知道有这个口子也找不到它。
    assert "MEDRADAR_RECALL_SCOPE_CLASSES" in html


def test_a_missing_ledger_yields_nothing_rather_than_a_broken_page(tmp_path):
    """`/ops` 是运维页：账本缺失时页面必须还在，缺的只是这一块。"""
    assert _scope_block(tmp_path) == ""


def test_the_block_is_read_only_because_the_switch_needs_a_restart(tmp_path):
    """没有按钮、没有表单 —— 写操作要重启服务才生效，页内按钮会让人以为点完就生效了。"""
    _make_ledger(tmp_path, inside=1, outside=1)
    html = _scope_block(tmp_path)
    assert "<form" not in html
    assert "<button" not in html
