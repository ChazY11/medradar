"""R7: `/ops` 上「被挡掉的是哪些代码族」—— 把范围从一个数字变成能看见的东西.

2026-12-14。上一块说「在范围 10 条、范围外 165 条」，说明**有多少**被挡，说明不了**被挡的是什么**。
而后者才决定要不要扩：近 30 天被挡最多的是几类耗材代码，同时里面还有影像与放疗（核磁、血管造影）。

长尾是本块要传达的一半信息：77/111 个代码只出现一次，说明这不是漏掉了一棵子树，是**一族定义**的问题。
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, ".")
from medradar.radar.pages import _excluded_block  # noqa: E402


def _ledger(root: Path, rows: list[tuple[str, str]], *, reason: str = '["OUT_OF_SCOPE"]') -> None:
    connection = sqlite3.connect(root / "radar.db")
    connection.executescript(
        """
        CREATE TABLE observation (
            observation_id INTEGER PRIMARY KEY, source TEXT, title TEXT, published_at TEXT);
        CREATE TABLE admission_current (
            observation_id INTEGER PRIMARY KEY, decision TEXT, features TEXT, reasons TEXT);
        """
    )
    for index, (title, code) in enumerate(rows, start=1):
        connection.execute("INSERT INTO observation VALUES (?,?,?,?)",
                           (index, "openfda_recall", title, "2026-12-10"))
        features = json.dumps({"recall_screen": {"code": code}})
        connection.execute("INSERT INTO admission_current VALUES (?,?,?,?)",
                           (index, "EXCLUDED", features, reason))
    connection.commit()
    connection.close()


def test_the_block_lists_the_top_codes_with_counts_and_a_sample(tmp_path):
    rows = [("Recalled Pacemaker Kit", "ABC")] * 3
    rows += [("Some X-Ray System", "XYZ")]
    rows += [("Another Device", "QQQ")]
    _ledger(tmp_path, rows)
    html = _excluded_block(tmp_path)
    assert "被挡掉的是哪些代码族" in html
    assert "<code>ABC</code> 3 条" in html
    assert "Recalled Pacemaker Kit" in html
    # 2026-12-14：被挡的理由显示在这一行上 —— 「为什么没出现在雷达上」的直接答案。
    assert "被挡理由：" in html
    assert "OUT_OF_SCOPE" in html
    # 两个只出现一次的代码 → 长尾 2
    assert "2</b> 个代码只出现一次" in html


def test_the_block_reports_the_total_and_the_code_count(tmp_path):
    _ledger(tmp_path, [("a", "AAA"), ("b", "BBB")])
    html = _excluded_block(tmp_path)
    assert "共 2 条被挡" in html
    assert "2</b> 个产品代码" in html


def test_a_missing_ledger_yields_nothing(tmp_path):
    assert _excluded_block(tmp_path) == ""


def test_no_excluded_rows_yields_nothing(tmp_path):
    connection = sqlite3.connect(tmp_path / "radar.db")
    connection.executescript(
        """
        CREATE TABLE observation (
            observation_id INTEGER PRIMARY KEY, source TEXT, title TEXT, published_at TEXT);
        CREATE TABLE admission_current (
            observation_id INTEGER PRIMARY KEY, decision TEXT, features TEXT);
        """
    )
    connection.commit()
    connection.close()
    assert _excluded_block(tmp_path) == ""
