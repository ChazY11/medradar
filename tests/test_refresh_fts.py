"""refresh_fts 的 in_sync：gap 非零时不得报「已同步」。

第 488 轮：stall_audit 判「已同步」的唯一依据是 refresh_fts 写出的 in_sync
（第 283 轮修的就是这条）。若 in_sync 退化成恒 True，一张仍在追赶的索引会被
判成已同步，stall_audit 就不再报停摆——正是这个工具要防的假结论。
"""

from __future__ import annotations

import sqlite3

from tools.refresh_fts import refresh


def _make_db(path, *, extra_index_row: bool) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE udi_device (rowid INTEGER PRIMARY KEY, version_or_model TEXT, brand_name TEXT)")
        connection.execute("INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (1, 'K263827', 'ACME')")
        connection.execute("INSERT INTO udi_device(rowid, version_or_model, brand_name) VALUES (2, 'K263828', 'ACME')")
        for table, column in (("udi_model_fts", "version_or_model"), ("udi_brand_fts", "brand_name")):
            connection.execute(f"CREATE VIRTUAL TABLE {table} USING fts5({column}, tokenize='trigram')")
        if extra_index_row:
            # 索引里多出一条已不存在的设备：rows > expected，gap 为负。
            connection.execute("INSERT INTO udi_model_fts(rowid, version_or_model) VALUES (99, 'K000000')")
        connection.commit()
    finally:
        connection.close()


def test_in_sync_true_when_rows_match_expected(tmp_path):
    """索引与源表一致时 in_sync 必须为 True，total_gap 为 0。"""
    db = tmp_path / "ref.db"
    _make_db(db, extra_index_row=False)
    result = refresh(str(db))
    assert result["ok"] is True, result
    assert result["total_gap"] == 0, result
    assert result["in_sync"] is True, result


def test_in_sync_false_when_index_has_stale_row(tmp_path):
    """索引里多出一条已删除的设备时，in_sync 必须为 False。

    这正是「可搜到一条已不存在的设备」——比缺行更隐蔽，必须由 gap 暴露。
    """
    db = tmp_path / "ref.db"
    _make_db(db, extra_index_row=True)
    result = refresh(str(db))
    assert result["ok"] is False, result
    assert result["total_gap"] != 0, result
    assert result["in_sync"] is False, result
