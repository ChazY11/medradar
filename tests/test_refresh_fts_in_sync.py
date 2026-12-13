"""第 542 轮：守住 tools/refresh_fts.py 的 in_sync 判据。

in_sync 是 stall_audit 判「索引已同步、0 新增是对的」的唯一依据（第 283 轮实测：
udi_model_fts rows == expected == 5,258,131 时 indexed:0 被误判成停摆 11 晚）。
这里用内存库造两张假表，验证：
  * rows == expected 时 in_sync 为 True、total_gap 为 0；
  * 任一表 rows < expected（有 gap）时 in_sync 为 False、total_gap 为正。
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.refresh_fts import TABLES, refresh  # noqa: E402


def _make_db(tmp_path: Path, *, drop_one: bool) -> str:
    db = str(tmp_path / "ref.db")
    connection = sqlite3.connect(db)
    try:
        connection.execute("CREATE TABLE udi_device (rowid INTEGER PRIMARY KEY, version_or_model TEXT, brand_name TEXT)")
        connection.executemany(
            "INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (?, ?, ?)",
            [(1, "M1", "B1"), (2, "M2", "B2"), (3, None, "B3")],
        )
        for table, column in TABLES:
            connection.execute(f"CREATE VIRTUAL TABLE {table} USING fts5({column}, tokenize='trigram')")
        connection.commit()
    finally:
        connection.close()
    return db


def test_in_sync_true_when_rows_equal_expected(tmp_path):
    db = _make_db(tmp_path, drop_one=False)
    result = refresh(db)
    assert result["ok"] is True, result
    assert result["total_gap"] == 0, result
    assert result["in_sync"] is True, result
    for table, _ in TABLES:
        entry = result["tables"][table]
        assert entry["rows"] == entry["expected"], entry


def test_in_sync_false_when_a_table_has_gap(tmp_path):
    db = _make_db(tmp_path, drop_one=False)
    # 先同步一次，再删掉索引里的一行，制造 rows < expected 的缺口。
    refresh(db)
    connection = sqlite3.connect(db)
    try:
        table = TABLES[0][0]
        connection.execute(f"DELETE FROM {table} WHERE rowid = 1")
        connection.commit()
    finally:
        connection.close()
    result = refresh(db)
    assert result["ok"] is False, result
    assert result["total_gap"] > 0, result
    assert result["in_sync"] is False, result
