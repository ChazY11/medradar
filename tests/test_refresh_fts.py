"""refresh_fts 的顶层 in_sync / total_gap 是 stall_audit 判断「停摆」的唯一依据。

第 283 轮把这两个字段提到顶层，因为账本只记每张表的第一个 indexed 数，
一张已同步完的索引永远显示 indexed: 0，stall_audit 会读成「连续 N 晚无新增」。
这里用内存 sqlite 造两张假表，锁住：
  * rows == expected 时 in_sync 为 True、total_gap 为 0；
  * 任一表有 gap 时 in_sync 为 False，且 total_gap 是带符号的差。
"""

from __future__ import annotations

import sqlite3

from tools import refresh_fts


def _make_db(tmp_path, *, drop_one: bool = False):
    """造一个最小 udi_device + 两张 fts 表，模拟 refresh 的读写面。"""
    db = tmp_path / "ref.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE udi_device (rowid INTEGER PRIMARY KEY, version_or_model TEXT, brand_name TEXT)")
    conn.executemany(
        "INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (?,?,?)",
        [(1, "M1", "B1"), (2, "M2", "B2"), (3, None, "B3")],
    )
    for table, column in refresh_fts.TABLES:
        conn.execute(f"CREATE VIRTUAL TABLE {table} USING fts5({column}, tokenize='trigram')")
    conn.commit()
    conn.close()
    return db


def test_in_sync_true_when_rows_match_expected(tmp_path):
    db = _make_db(tmp_path)
    result = refresh_fts.refresh(str(db))
    assert result["ok"] is True
    assert result["total_gap"] == 0
    assert result["in_sync"] is True
    # 每张表都真的建好了索引，且 rows == expected
    for table, _ in refresh_fts.TABLES:
        entry = result["tables"][table]
        assert entry["rows"] == entry["expected"]
        assert "gap" not in entry


def test_a_gap_in_any_table_breaks_in_sync(tmp_path):
    db = _make_db(tmp_path)
    # 先同步一次，再删掉索引里的一行，制造 stale 索引（rows < expected）
    refresh_fts.refresh(str(db))
    conn = sqlite3.connect(db)
    conn.execute("DELETE FROM udi_model_fts WHERE rowid = 1")
    conn.commit()
    conn.close()

    result = refresh_fts.refresh(str(db))
    assert result["ok"] is False
    assert result["in_sync"] is False
    # 带符号：expected - rows，缺一行 => +1
    assert result["total_gap"] == 1
    assert result["tables"]["udi_model_fts"]["gap"] == 1
